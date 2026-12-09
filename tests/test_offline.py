import asyncio
import atexit
import json
import os
import shutil
import sys
import tempfile

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
# everything the test writes (workspace, results, logs, diff logs) goes to a
# temporary directory, never to the benchmark's own
SCRATCH = tempfile.mkdtemp(prefix="bench_test_offline_")
atexit.register(shutil.rmtree, SCRATCH, ignore_errors=True)
# the paper's settings: what the test needs besides them it sets itself
with open(os.path.join(SCRATCH, "config.yaml"), "w") as f:
    yaml.safe_dump({"source_arch": "x86_64", "target_arch": "ppc64le"}, f)
os.environ["BENCH_CONFIG"] = os.path.join(SCRATCH, "config.yaml")
os.environ["BENCH_OUTPUT_ROOT"] = SCRATCH
os.environ["BENCH_DIFF_LOG_DIR"] = os.path.join(SCRATCH, "diff_logs")
os.environ["API_KEY"] = "offline-test"
os.environ["API_BASE_URL"] = "http://127.0.0.1:9/v1"
os.environ["OBS_USER"] = os.environ["OBS_PASSWORD"] = ""
# a read-only build directory (dependency sources of build-recipe cases)
READONLY = os.path.join(SCRATCH, "readonly")
os.makedirs(READONLY, exist_ok=True)
with open(os.path.join(READONLY, "dep.bzl"), "w") as f:
    f.write("cpu = select({'x86': 1})\n")
os.environ["BENCH_READONLY_DIRS"] = READONLY

from openai.types.chat.chat_completion import Choice  # noqa: E402
import client  # noqa: E402

PKG = "zita-resampler"
TMP = os.path.join(SCRATCH, "temp_workspace", PKG)


def call(i, name, **args):
    return {"id": f"call_{i}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}


SCRIPT = [
    [call(1, "get_file_content_tool", file_path=f"{TMP}/log_failed.txt"),
     call(2, "get_file_content_tool", file_path=f"{TMP}/zita-resampler.spec")],
    [call(3, "check_build_result", input_dir=TMP, package_name=PKG)],
    [call(4, "get_structure_of_files", package_path=TMP)],
    [call(5, "get_structure_of_files", package_path=TMP)],
    [call(6, "get_structure_of_files", package_path=TMP)],
    [call(7, "get_structure_of_files", package_path=TMP)],
    [call(8, "reset_package_cache_tool", package_name=PKG),
     call(9, "get_file_content", file_path=f"{TMP}/log_failed.txt")],
    None,
]


def validate_conversation(messages):
    i = 0
    while i < len(messages):
        m = messages[i]
        if m["role"] == "assistant" and m.get("tool_calls"):
            ids = {t["id"] for t in m["tool_calls"]}
            got = set()
            j = i + 1
            while j < len(messages) and messages[j]["role"] == "tool":
                got.add(messages[j]["tool_call_id"])
                j += 1
            assert got == ids, f"message {i}: expected responses {ids}, got {got}"
            i = j
        else:
            i += 1


class ScriptedClient(client.AutoRepairClient):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.step = 0
        self.seen = []
        self.script = SCRIPT
        self.reasoning = None

    def _chat(self, messages, tools):
        validate_conversation(messages)
        self.seen = messages
        calls = self.script[self.step]
        self.step += 1
        self.usage["llm_calls"] += 1
        if calls == "EMPTY":
            return Choice.model_validate({"index": 0, "finish_reason": "stop",
                                          "message": {"role": "assistant", "content": ""}})
        msg = {"role": "assistant", "content": None if calls else "done", "tool_calls": calls}
        if self.reasoning:
            msg["reasoning"] = self.reasoning
        return Choice.model_validate({"index": 0, "finish_reason": "tool_calls" if calls else "stop",
                                      "message": msg})


async def main():
    llm = client.LLMConfig(provider="openai", model="scripted")
    cli = ScriptedClient(llm=llm)
    assert await cli.connect()
    try:
        tools = [t for t in await cli.list_tools_openai_format() if t["function"]["name"] in client.LLM_TOOLS]
        assert sorted(t["function"]["name"] for t in tools) == sorted(client.LLM_TOOLS), tools
        init = json.loads((await cli.session.call_tool("init_package_environment_tool", {
            "base_dir": cli.base_dir, "package_name": PKG,
            "temp_work_dir": cli.temp_work_dir, "result_dir": cli.result_dir})).content[0].text)
        assert init["success"], init
        assert os.path.exists(f"{TMP}/log_failed_original.txt"), "original log not kept"
        cli.usage = {k: 0 for k in ("llm_calls", "tool_calls", "prompt_tokens", "completion_tokens",
                                    "cached_tokens", "cache_write_tokens", "text_tool_calls", "cost_usd")}
        cli.timing = {k: 0.0 for k in ("llm_seconds", "upload_seconds",
                                       "build_check_seconds", "other_tool_seconds")}
        cli.dirty = cli.unchecked_upload = False
        messages = [{"role": "system", "content": "test"}, {"role": "user", "content": "go"}]
        text, ok, summary = await cli._llm_tools_loop(PKG, init["package_path"], messages, tools)
        assert not ok and text == "done"
        assert summary["ended_by"] == "no_tool_calls" and summary["final_check"] is None, summary
        assert messages[-1] == {"role": "assistant", "content": "done"}, "the closing reply was not kept"
        tool_msgs = {m["tool_call_id"]: m["content"] for m in messages if m["role"] == "tool"}
        validate_conversation(messages)
        assert "arm_neon.h" in tool_msgs["call_1"], "log was not read"
        assert tool_msgs["call_2"].startswith("#"), "spec was not read"
        assert tool_msgs["call_3"].startswith("ERROR: Cannot call check_build_result")
        assert "exceeded max repeat count" in tool_msgs["call_7"], tool_msgs["call_7"][:200]
        for cid in ("call_8", "call_9"):
            assert tool_msgs[cid].startswith("Error: unknown tool"), tool_msgs[cid][:200]
        assert "truncated" not in tool_msgs["call_4"] or len(tool_msgs["call_4"]) < 41000
        print(f"loop: OK ({cli.usage['tool_calls']} tool calls, valid conversation)")

        # an empty reply is retried instead of ending the attempt
        client.EMPTY_REPLY_RETRIES = 2
        cli.script, cli.step = [[call(20, "get_file_content_tool", file_path=f"{TMP}/log_failed.txt")], "EMPTY",
                                [call(21, "get_file_content_tool", file_path=f"{TMP}/zita-resampler.spec")], None], 0
        messages = [{"role": "system", "content": "test"}, {"role": "user", "content": "go"}]
        text, ok, summary = await cli._llm_tools_loop(PKG, init["package_path"], messages, tools)
        assert summary["ended_by"] == "no_tool_calls" and summary["rounds"] == 2 and summary["empty_replies"] == 1, summary
        assert any("Your last reply was empty" in str(m.get("content")) for m in messages)
        client.EMPTY_REPLY_RETRIES = 0
        print("empty replies: OK (retried, the attempt goes on)")

        # rounds without a change or a build: the framework tells the model to build
        client.BUILD_DROUGHT_NOTE, _max_rounds, cli.max_tool_rounds = True, cli.max_tool_rounds, 8   # a quarter: 2
        cli.script, cli.step = [[call(23, "get_file_content_tool", file_path=f"{TMP}/log_failed.txt")],
                                [call(24, "get_file_content_tool", file_path=f"{TMP}/zita-resampler.spec")],
                                [call(25, "get_structure_of_files", package_path=TMP)], None], 0
        messages = [{"role": "system", "content": "test"}, {"role": "user", "content": "go"}]
        _, _, summary = await cli._llm_tools_loop(PKG, init["package_path"], messages, tools)
        noted = [m["tool_call_id"] for m in messages
                 if m.get("role") == "tool" and "2 rounds without a change to the package" in m["content"]]
        assert noted == ["call_24"] and summary["drought_notes"] == 1, (noted, summary)
        assert client.drought_rounds(20) == 5 and client.drought_rounds(60) == 15 and client.drought_rounds(3) == 1
        client.BUILD_DROUGHT_NOTE, cli.max_tool_rounds = False, _max_rounds
        assert client.drought_rounds(20) == 0
        # a build that failed the same way as the previous one is pointed out
        client.REPEATED_FAILURE_NOTE = True
        cli.package_path, cli.attempt, cli.builds, cli.last_failure = TMP, 3, [], None
        log_path = os.path.join(TMP, "log_failed.txt")
        saved_log = open(log_path).read()
        try:
            cli._track_package_state("check_build_result", "Build result: Build failed! x")
            assert cli.last_failure_note == ""
            cli._track_package_state("check_build_result", "Build result: Build failed! x")
            assert "failed in the same way as the previous build (attempt 3)" in cli.last_failure_note
            open(log_path, "w").write(saved_log + "\nother.c:1:1: error: something else\n")
            cli._track_package_state("check_build_result", "Build result: Build failed! x")
            assert cli.last_failure_note == ""
            cli._track_package_state("check_build_result", "Build result: Build succeeded! x")
            assert cli.last_failure is None and cli.last_failure_note == ""
        finally:
            open(log_path, "w").write(saved_log)
            client.REPEATED_FAILURE_NOTE = False
            cli.last_failure_note = ""
        print("stuck attempts: OK (rounds without a change or build, a failure the same as the previous one)")

        # the model's reasoning is saved with its replies but never sent back
        cli.script, cli.step = [[call(22, "get_file_content_tool", file_path=f"{TMP}/log_failed.txt")], None], 0
        cli.reasoning = "the error is in the dependency"
        messages = [{"role": "system", "content": "test"}, {"role": "user", "content": "go"}]
        await cli._llm_tools_loop(PKG, init["package_path"], messages, tools)
        cli.reasoning = None
        assert messages[2]["reasoning"] == "the error is in the dependency", messages[2]
        assert not any("reasoning" in m for m in client.api_messages(messages))
        assert "dependency" not in cli._notes(messages)
        print("reasoning: OK (kept in the transcript, not sent to the model)")

        # a local model server (OpenAI-compatible, no key, vLLM-style reasoning)
        import http.server
        import threading
        seen = {}

        class FakeServer(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def reply(self, body):
                data = json.dumps(body).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                self.reply({"object": "list", "data": [{"id": "local-coder", "object": "model"}]})

            def do_POST(self):
                seen["auth"] = self.headers.get("Authorization")
                seen["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                self.reply({"id": "x", "object": "chat.completion", "created": 0, "model": "local-coder",
                            "choices": [{"index": 0, "finish_reason": "tool_calls", "message": {
                                "role": "assistant", "content": None, "reasoning_content": "read the log first",
                                "tool_calls": [call(30, "get_file_content_tool", file_path=f"{TMP}/log_failed.txt")]}}],
                            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}})

        server = http.server.HTTPServer(("127.0.0.1", 0), FakeServer)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        saved = {k: os.environ.pop(k, None) for k in ("API_KEY", "API_BASE_URL")}
        try:
            os.environ["API_BASE_URL"] = f"http://127.0.0.1:{server.server_port}/v1"
            local = client.LLMConfig(provider="openai", model="local-coder")
            assert local.api_key == "none", "a local server needs no key"
            resp = local.make_client().chat.completions.create(
                model="local-coder", messages=[{"role": "user", "content": "go"}], tools=tools)
            message = resp.choices[0].message
            assert message.tool_calls[0].function.name == "get_file_content_tool"
            assert client.message_reasoning(message) == "read the log first"
            assert seen["auth"] == "Bearer none" and "provider" not in seen["body"], seen
            made = local.make_client()
            assert made.max_retries == 0, "only the framework retries, and it logs each retry"
            saved_timeout = os.environ.pop("LLM_TIMEOUT", None)
            try:
                assert made.timeout == 1800 == client.request_timeout(os.environ["API_BASE_URL"]), made.timeout
                assert client.request_timeout("https://openrouter.ai/api/v1") == 600
                os.environ["LLM_TIMEOUT"] = "90"
                assert client.request_timeout(os.environ["API_BASE_URL"]) == 90
            finally:
                os.environ.pop("LLM_TIMEOUT", None)
                if saved_timeout is not None:
                    os.environ["LLM_TIMEOUT"] = saved_timeout
            assert client.is_local_url("http://127.0.0.1:11434/v1") and client.is_local_url("http://10.20.21.2:8000/v1")
            assert not client.is_local_url("https://openrouter.ai/api/v1")
            assert client.api_base("http://user:pw@127.0.0.1:11434/v1") == "http://127.0.0.1:11434"
            try:
                os.environ["API_BASE_URL"] = "https://api.example.com/v1"
                client.LLMConfig(provider="openai", model="m")
                raise AssertionError("a remote API without a key must be refused")
            except RuntimeError:
                pass
        finally:
            server.shutdown()
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        print("local model server: OK (no key, tool calls, vLLM-style reasoning, local URLs)")

        # tool calls written as text become tool calls; prompt cache breakpoints
        class TextServer(FakeServer):
            def do_POST(self):
                seen["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                self.reply({"id": "x", "object": "chat.completion", "created": 0, "model": "m",
                            "choices": [{"index": 0, "finish_reason": "stop", "message": {
                                "role": "assistant", "content": (
                                    'Reading the log.\n<tool_call>\n{"name": "get_file_content_tool", '
                                    f'"arguments": {{"file_path": "{TMP}/log_failed.txt"}}}}\n</tool_call>')}}],
                            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15,
                                      "prompt_tokens_details": {"cached_tokens": 7, "cache_write_tokens": 3}}})

        import openai
        server = http.server.HTTPServer(("127.0.0.1", 0), TextServer)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        saved_client = cli.client
        try:
            cli.client = openai.OpenAI(api_key="none", base_url=f"http://127.0.0.1:{server.server_port}/v1")
            conversation = [{"role": "system", "content": "sys"}, {"role": "user", "content": "go"},
                            {"role": "assistant", "content": None, "tool_calls": [call(40, "get_structure_of_files")]},
                            {"role": "tool", "tool_call_id": "call_40", "content": "first"},
                            {"role": "tool", "tool_call_id": "call_41", "content": "second"}]
            cli.prompt_cache = True
            choice = client.AutoRepairClient._chat(cli, conversation, tools)
            assert [t.function.name for t in choice.message.tool_calls] == ["get_file_content_tool"], choice
            assert json.loads(choice.message.tool_calls[0].function.arguments) == {"file_path": f"{TMP}/log_failed.txt"}
            assert choice.message.content == "Reading the log." and cli.usage["text_tool_calls"] == 1
            assert cli.usage["cached_tokens"] >= 7 and cli.usage["cache_write_tokens"] >= 3, cli.usage
            sent = seen["body"]["messages"]
            marked = [i for i, m in enumerate(sent) if isinstance(m["content"], list)
                      and m["content"][-1].get("cache_control") == {"type": "ephemeral"}]
            assert marked == [0, 1, 4], sent     # system, the input before the latest reply, the last input
            assert "cache_control" not in json.dumps(conversation)
            cli.prompt_cache = False
            client.AutoRepairClient._chat(cli, conversation, tools)
            assert "cache_control" not in json.dumps(seen["body"]), seen["body"]
            assert client.prompt_cache_on("anthropic/claude-haiku-5.5") and not client.prompt_cache_on("deepseek/x")
            client.TEXT_TOOL_CALLS = False
            assert not client.AutoRepairClient._chat(cli, conversation, tools).message.tool_calls
        finally:
            client.TEXT_TOOL_CALLS = True
            cli.client = saved_client
            server.shutdown()
        print("text tool calls and prompt cache: OK (calls taken from the text, breakpoints for Claude, "
              "cache tokens counted)")

        # passing provider errors (e.g. rate limits reported as 413) are retried
        import httpx
        import openai
        client.MODEL_RETRY_WAITS = (0, 0)
        calls = []

        def flaky_create(**kwargs):
            calls.append(1)
            if len(calls) < 3:
                raise openai.APIStatusError("rate limit", response=httpx.Response(
                    413, request=httpx.Request("POST", "http://x")), body=None)
            return "reply"
        cli.client = type("C", (), {"chat": type("Ch", (), {"completions": type("Co", (), {
            "create": staticmethod(flaky_create)})})})()
        assert cli._create_with_retries(model="m") == "reply" and len(calls) == 3
        calls.clear()
        cli.client.chat.completions.create = staticmethod(lambda **kw: (_ for _ in ()).throw(openai.APIStatusError(
            "bad request", response=httpx.Response(400, request=httpx.Request("POST", "http://x")), body=None)))
        try:
            cli._create_with_retries(model="m")
            raise AssertionError("a 400 error must not be retried")
        except openai.APIStatusError as e:
            assert e.status_code == 400
        print("model calls: OK (passing provider errors retried, others raised)")

        cases = {
            "Build result: Build succeeded! The build has been successfully completed.": True,
            "Build result: Build broken! OBS could not process the sources: x": False,
            "Build result: Build failed! The failed log has been updated to: temp_workspace/tokio/log_failed.txt": False,
            "Build result: Build unresolvable! The build can not begin: nothing provides foo": False,
            "Build result: Build timeout! The build has not been completed within 3600 seconds.": False,
        }
        for text_in, expected in cases.items():
            got = json.loads((await cli.session.call_tool("parse_build_result_tool", {
                "result_content": text_in, "package_name": PKG})).content[0].text)["success"]
            assert got == expected, (text_in, got)
        print("parser: OK (only 'Build succeeded!' counts as success)")

        spec = f"{TMP}/zita-resampler.spec"
        old = open(spec, encoding="utf-8").read()
        new = old.replace("%ifnarch x86_64", "%ifarch aarch64", 1)
        assert new != old
        (await cli.session.call_tool("modify_file_tool", {"file_path": spec, "new_content": new}))
        upd = json.loads((await cli.session.call_tool("update_prompt_with_history_tool", {
            "package_name": PKG, "package_path": TMP, "build_attempt": 2,
            "formatted_prompt": "system"})).content[0].text)["messages"][1]["content"]
        assert "File: zita-resampler.spec" in upd and "+%ifarch aarch64" in upd, upd[:500]
        print("history: OK (modify_file_tool feeds the next attempt's prompt)")

        async def tool(name, **args):
            return (await cli.session.call_tool(name, args)).content[0].text

        assert (await tool("get_file_content_tool", file_path="/etc/hostname")).startswith("Error:"), "path guard"
        assert "outside the package workspace" in await tool("modify_file_tool", file_path="client.py", new_content="x")
        assert (await tool("modify_file_tool", file_path=f"{TMP}/new-fix.patch",
                           new_content="--- a/x\n+++ b/x\n@@ -1,2 +1,2 @@\n-a\n+b\n")).startswith("Success: Created")
        bad = open(f"data/x86_64_to_ppc64le/{PKG}/disable-sse.patch").read().replace("+CPPFLAGS += -DENABLE_NEON\n", "")
        assert "Warning: this patch is malformed" in await tool("modify_file_tool", file_path=f"{TMP}/disable-sse.patch", new_content=bad)
        good = open(f"data/x86_64_to_ppc64le/{PKG}/disable-sse.patch").read()
        assert "final newline was added" in await tool("modify_file_tool", file_path=f"{TMP}/disable-sse.patch",
                                                       new_content=good.rstrip("\n"))
        assert open(f"{TMP}/disable-sse.patch").read() == good, "final newline restored"
        await tool("modify_file_tool", file_path=f"{TMP}/no-eol.txt", new_content="x\n")
        open(f"{TMP}/no-eol.txt", "w").write("x")
        await tool("modify_file_tool", file_path=f"{TMP}/no-eol.txt", new_content="y")
        assert open(f"{TMP}/no-eol.txt").read() == "y", "files without a final newline are kept so"
        assert "belongs to the benchmark framework" in await tool(
            "modify_file_tool", file_path=f"{TMP}/log_failed_original.txt", new_content="x")
        spec_path = f"{TMP}/zita-resampler.spec"
        assert (await tool("replace_in_file_tool", file_path=spec_path, old_text="Name:", new_text="Name: ")
                ).startswith("Success: Replaced 1 occurrence")
        assert "not found" in await tool("replace_in_file_tool", file_path=spec_path, old_text="no such text",
                                         new_text="x")
        assert "occurs" in await tool("replace_in_file_tool", file_path=spec_path, old_text="%", new_text="%")
        assert "outside the package workspace" in await tool("replace_in_file_tool", file_path="client.py",
                                                             old_text="import", new_text="x")
        found = await tool("search_files_tool", path=TMP, pattern="^Name: ", file_glob="*.spec")
        assert found.startswith(f"{TMP}/zita-resampler.spec:"), found
        assert "dep.bzl:1:" in await tool("search_files_tool", path=READONLY, pattern="select")
        assert (await tool("get_file_content_tool", file_path=f"{READONLY}/dep.bzl")).startswith("cpu = ")
        assert (await tool("modify_file_tool", file_path=f"{READONLY}/dep.bzl", new_content="x")).startswith("Error")
        assert (await tool("search_files_tool", path="/etc", pattern="root")).startswith("Error")
        shallow = json.loads(await tool("get_structure_of_files", package_path=os.path.dirname(TMP), max_depth=1))
        assert shallow["structure"][os.path.basename(os.path.dirname(TMP))][PKG].startswith("<"), shallow
        part = await tool("get_file_content_tool", file_path=f"{TMP}/log_failed.txt", start_line=2, max_lines=3)
        assert part.startswith("[lines 2-4 of "), part[:80]
        print("file tools: OK (workspace guard, new files, patch check, final newline, line ranges,"
              " replace, search, read-only build dirs, structure depth)")

        assert (await tool("extract_archive_tool", package_path=TMP)).startswith("Successfully extracted")
        assert (await tool("extract_archive_tool", package_path=TMP)).startswith("Already extracted")
        assert (await tool("compress_to_archive_tool", package_path=TMP)).startswith("No files inside")
        assert (await tool("extract_archive_tool", package_path=TMP)).startswith("Successfully extracted")
        mk = f"{TMP}/extracted/zita-resampler-1.11.2/source/Makefile"
        await tool("modify_file_tool", file_path=mk, new_content=open(mk).read() + "# edited\n")
        assert (await tool("compress_to_archive_tool", package_path=TMP)).startswith("Success: Compressed")
        print("archive tools: OK (no silent re-extraction, unchanged archives kept)")

        up = (await cli.session.call_tool("upload_file_to_obs_tool", {"package_path": TMP})).content[0].text
        assert "credentials missing" in up, up
        print("upload without credentials: OK (explicit error, no OBS call)")
    finally:
        await cli.cleanup()


asyncio.run(main())

# llm.extra_tools: true adds the three extra tools to the paper's; a list (of
# older versions) is refused, so that a subset is not taken for all three
assert client.llm_tools({}) == client.PAPER_TOOLS and client.llm_tools({"extra_tools": False}) == client.PAPER_TOOLS
assert client.llm_tools({"extra_tools": True}) == client.PAPER_TOOLS + client.EXTRA_TOOLS
try:
    client.llm_tools({"extra_tools": ["search_files_tool"]})
    raise AssertionError("a list of extra tools was taken")
except SystemExit as e:
    assert "true or false" in str(e), e
print("extra tools: OK (true or false; a list of before refused)")

# run_command_tool needs a build recipe's environment on this host: RPM cases,
# built on OBS, are not offered it; the prompt describes an OBS test package
_offered = [{"type": "function", "function": {"name": n}} for n in client.PAPER_TOOLS + client.EXTRA_TOOLS]
assert "run_command_tool" in [t["function"]["name"] for t in client.case_tools("recipe", _offered)]
assert [t["function"]["name"] for t in client.case_tools("rpm", _offered)] == \
    list(client.PAPER_TOOLS) + ["search_files_tool", "replace_in_file_tool"]
import tools.auto_repair.acceptance as acceptance_mod  # noqa: E402
_tests = tempfile.mkdtemp()
_dirs = (client.obs_acceptance.ACCEPTANCE_DIR, acceptance_mod.ACCEPTANCE_DIR)
try:
    client.obs_acceptance.ACCEPTANCE_DIR = acceptance_mod.ACCEPTANCE_DIR = _tests
    assert client.acceptance_note({"direction": "a_to_b"}, "pkg") == ""
    os.makedirs(os.path.join(_tests, "a_to_b", "pkg"))
    open(os.path.join(_tests, "a_to_b", "pkg", "pkg-acceptance.spec"), "w").write("Name: pkg-acceptance\n")
    _note = client.acceptance_note({"direction": "a_to_b"}, "pkg")
    assert "pkg-acceptance.spec` in the same OBS repository" in _note and "{target_arch}" in _note, _note
    open(os.path.join(_tests, "a_to_b", "pkg.sh"), "w").write("true\n")
    assert "runs the acceptance test" in client.acceptance_note({"direction": "a_to_b"}, "pkg")
finally:
    client.obs_acceptance.ACCEPTANCE_DIR, acceptance_mod.ACCEPTANCE_DIR = _dirs
    shutil.rmtree(_tests)
print("case tools: OK (no run_command_tool for RPM cases; the prompt describes their OBS test package)")

# the model is told how many rounds are left when half and a quarter of them are
_notices = client.ROUND_NOTICES
try:
    client.ROUND_NOTICES = True
    assert client.notice_rounds(20) == [10, 5] and client.notice_rounds(60) == [30, 15], client.notice_rounds(60)
    assert client.notice_rounds(3) == [1] and client.notice_rounds(1) == []
    client.ROUND_NOTICES = False
    assert client.notice_rounds(20) == []
finally:
    client.ROUND_NOTICES = _notices

# what would make a provider reject every later request of the attempt
_bad = {"id": "1", "type": "function", "function": {"name": "modify_file_tool", "arguments": '{"a": "x\\"y" z"}'}}
assert client.valid_arguments(_bad)["function"]["arguments"] == "{}"
_good = {"id": "2", "type": "function", "function": {"name": "f", "arguments": '{"a": 1}'}}
assert client.valid_arguments(dict(_good))["function"]["arguments"] == '{"a": 1}'
_huge = "a" * (client.MAX_TOOL_RESULT_CHARS * 3) + "END"
_cut = client.cut_tool_result(_huge)
assert len(_cut) < client.MAX_TOOL_RESULT_CHARS + 100 and _cut.endswith("END") and "chars cut by the framework" in _cut
assert client.cut_tool_result("short") == "short"
print("request limits: OK (invalid tool arguments kept as {}, oversized tool results cut)")

# relative paths of a tool call are taken from the package directory, as the model means them
with tempfile.TemporaryDirectory() as _tmp:
    _ws = os.path.join(_tmp, "temp_workspace")
    _pkg = os.path.join(_ws, "p")
    os.makedirs(os.path.join(_pkg, "extracted"))
    open(os.path.join(_pkg, "p.spec"), "w").close()
    _cwd = os.getcwd()
    os.chdir(_tmp)
    try:
        _r = client.resolve_paths({"file_path": "p.spec", "package_path": "temp_workspace/p", "input_dir": "p",
                                   "path": "extracted/new.txt"}, _pkg, _ws)
        assert client.resolve_paths({"file_path": "/abs/x"}, _pkg, _ws) == {"file_path": "/abs/x"}
        assert client.resolve_paths({"file_path": "x"}, "", _ws) == {"file_path": "x"}
    finally:
        os.chdir(_cwd)
    assert _r == {"file_path": os.path.join(_pkg, "p.spec"), "package_path": _pkg, "input_dir": _pkg,
                  "path": os.path.join(_pkg, "extracted", "new.txt")}, _r
print("tool paths: OK (relative paths from the package directory, else the workspace or the current directory)")
print("round notices: OK (half and a quarter of the attempt's rounds)")

# beyond max_context_chars the oldest tool results are shortened at once to
# 80% of it, so that the next turns keep the conversation's start (and the
# prompt cache) as it is
_limit, client.MAX_CONTEXT_CHARS = client.MAX_CONTEXT_CHARS, 100000
try:
    conversation = [{"role": "system", "content": "s" * 2000}, {"role": "user", "content": "u" * 2000}]
    for n in range(20):
        conversation += [{"role": "assistant", "content": "", "tool_calls": [{"id": str(n)}]},
                         {"role": "tool", "content": f"{n}:" + "r" * 6000}]
    conversation[3]["content"] = "small"
    client.AutoRepairClient._compact(conversation)
    size = sum(len(str(m.get("content") or "")) + len(json.dumps(m.get("tool_calls") or "")) for m in conversation)
    results = [m["content"] for m in conversation if m["role"] == "tool"]
    k = sum(r.startswith("[older tool result shortened") for r in results)
    assert 74000 < size <= 80000, size
    assert results[0] == "small" and all(r.startswith("[older") for r in results[1:k + 1]), "the oldest first"
    assert all(len(r) > 6000 for r in results[k + 1:]) and k + 1 <= 12, "the latest 8 stay whole"
    assert conversation[0]["content"] == "s" * 2000 and conversation[1]["content"] == "u" * 2000
    before = json.dumps(conversation)
    conversation += [{"role": "assistant", "content": "", "tool_calls": [{"id": "x"}]},
                     {"role": "tool", "content": "r" * 6000}]
    client.AutoRepairClient._compact(conversation)
    assert json.dumps(conversation).startswith(before[:-1]), "the next turn leaves the conversation's start alone"
finally:
    client.MAX_CONTEXT_CHARS = _limit
print("context: OK (oldest tool results shortened at once to 80% of the limit, the latest and the prompts whole)")
print("\nALL TESTS PASSED")
