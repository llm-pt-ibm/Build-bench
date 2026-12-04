"""Write the acceptance test of a build-recipe case with a strong model.

The model reads the case (its sources, build.sh, its failure on the target)
and writes acceptance/<direction>/<case>.sh. No working build on the target
exists yet: the models under evaluation make it. So what can be checked now
is checked here, and the model sees the result: bash -n, the conventions, the
rules that hold statically, and a run of the test against the unbuilt package,
where it must fail (a test that passes there passes for anything). When the
test needs something from the network (a test framework, test data), the
model also writes the case's prepare script, which fetches it once with the
builds' network into the test's assets (tools/auto_repair/test_assets.py);
the test itself has no network. That the test passes with a correct build is
checked on an x86_64 host by dataset/validate_on_x86.sh, and on the target by
the runs.

The test is written only when the model finishes with a test that passes
those checks; the draft and the conversation are kept either way.
The model, its provider and temperature, the most rounds, the time of the run
against the unbuilt package, and where the test goes come from
acceptance.generation in bench.yaml; the options override them.

Usage: python dataset/gen_acceptance.py CASE [--model M] [--rounds N] [--provider P] [--temperature T]
                                         [--unbuilt-timeout S] [--force | --output FILE]
       (or: make gen-acceptance CASE=<name> [MODEL=...] [ROUNDS=...] [PROVIDER=...] [TEMPERATURE=...]
                                [UNBUILT_TIMEOUT=...] [FORCE=1 | OUT=<file>])"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

DEFAULT_MODEL = "anthropic/claude-opus-5.5"
DEFAULT_ROUNDS = 40
PROMPT = os.path.join(ROOT, "prompts", "acceptance_generation.txt")
DATASET = os.path.join(ROOT, "dataset")
MAX_RESULT = 30000           # characters of a tool result the model gets
DEFAULT_UNBUILT_TIMEOUT = 600   # seconds for the run against the unbuilt package

# commands that need the network, or install or change the system: the test
# runs without network, as a user, on what the build left
NETWORK = re.compile(
    r"\b(curl|wget|sudo|apt-get|apt|dnf|yum|(conda|mamba|micromamba)\s+install|pip3?\s+install"
    r"|npm\s+(install|ci)|git\s+(clone|fetch|pull)|go\s+(get|mod\s+download)|cargo\s+(install|fetch))\b")
# what may hold on the source architecture only
SOURCE_ARCH = re.compile(r"-march=|\bx86_64\b|\bamd64\b|\bSIGFPE\b|\b(sse[0-9.]*|avx[0-9]*)\b", re.I)


def code_lines(text: str) -> list:
    """(number, line) of the lines that are not comments, without the comment
    that may end them."""
    return [(n, re.sub(r"\s+#.*$", "", line)) for n, line in enumerate(text.splitlines(), 1)
            if line.strip() and not line.lstrip().startswith("#")]


def static_problems(text: str) -> tuple:
    """(errors, warnings) of a test, by its conventions and the rules that can
    be checked without running it. Errors block the test; warnings ask the
    model to make sure."""
    errors, warnings = [], []
    lines = text.splitlines()
    if not lines or lines[0].strip() != "#!/bin/bash":
        errors.append("the first line must be #!/bin/bash")
    if len(lines) < 2 or not lines[1].startswith("# "):
        errors.append("a comment that says what the test checks must follow the first line")
    code = code_lines(text)
    # -u and pipefail always; -e unless the test counts its failures itself
    if not any(re.search(r"\bset\s+-e?uo\s+pipefail\b", line) for _, line in code):
        errors.append("the test must run with set -euo pipefail (set -uo pipefail if it counts its failures)")
    if not any("BENCH_SRC_DIR" in line or "BENCH_BUILD_ROOT" in line for _, line in code):
        errors.append("the test must check what the build left in $BENCH_SRC_DIR")
    for n, line in code:
        m = NETWORK.search(line)
        if m:
            errors.append(f"line {n}: '{m.group(0)}' needs the network or changes the system; the test has neither")
        m = SOURCE_ARCH.search(line)
        if m:
            warnings.append(f"line {n} mentions '{m.group(0)}': make sure the check holds on the target architecture")
        if re.search(r"\bcargo\b.*--manifest-path", line):
            warnings.append(f"line {n}: cargo with --manifest-path does not read the crate's .cargo/config.toml; "
                            "run it from the crate's directory")
        if re.search(r"\bctest\b", line) and "--no-tests=error" not in line:
            warnings.append(f"line {n}: ctest passes when it finds no tests; add --no-tests=error")
    return errors, warnings


# what a prepare script must not do: change the system (it fetches into $BENCH_TEST_ASSETS only)
SYSTEM = re.compile(r"\b(sudo|apt-get|apt|dnf|yum|(conda|mamba|micromamba)\s+install)\b")
# what fetches whatever is newest, so that two hosts may fetch different files
UNPINNED = re.compile(r"/latest\b|\b(master|main|HEAD)\b(\.tar|\.zip|\b)")


def prepare_problems(text: str) -> tuple:
    """(errors, warnings) of a prepare script, as static_problems of a test."""
    errors, warnings = [], []
    lines = text.splitlines()
    if not lines or lines[0].strip() != "#!/bin/bash":
        errors.append("prepare script: the first line must be #!/bin/bash")
    if len(lines) < 2 or not lines[1].startswith("# "):
        errors.append("prepare script: a comment that says what it fetches must follow the first line")
    code = code_lines(text)
    if not any(re.search(r"\bset\s+-euo\s+pipefail\b", line) for _, line in code):
        errors.append("prepare script: it must run with set -euo pipefail")
    if not any("BENCH_TEST_ASSETS" in line for _, line in code):
        errors.append("prepare script: it must fetch into $BENCH_TEST_ASSETS")
    for n, line in code:
        m = SYSTEM.search(line)
        if m:
            errors.append(f"prepare script, line {n}: '{m.group(0)}' changes the system; fetch into "
                          "$BENCH_TEST_ASSETS instead")
        m = UNPINNED.search(line)
        if m:
            warnings.append(f"prepare script, line {n}: '{m.group(0)}' may fetch something newer on another host; "
                            "fetch a fixed version (a tag, a commit, a release)")
    return errors, warnings


class Case:
    """The case: its directory, environment, failure and evidence."""

    def __init__(self, name: str):
        from tools.auto_repair import bench_config
        from tools.auto_repair.case_type import case_environment, case_type
        info = bench_config.load()
        self.name = name
        self.source_arch, self.target_arch = info["source_arch"], info["target_arch"]
        self.direction = f"{self.source_arch}_to_{self.target_arch}"
        self.dir = os.path.join(bench_config.run_paths(info)["base_dir"], name)
        if not os.path.isdir(self.dir):
            sys.exit(f"error: no case {os.path.relpath(self.dir, ROOT)}")
        if case_type(self.dir) != "recipe":
            sys.exit(f"error: {name} is not a build-recipe case")
        self.env = case_environment(self.dir) or ""
        self.test = os.path.join(ROOT, "acceptance", self.direction, f"{name}.sh")

    def evidence(self) -> str:
        """What the dataset records of the case's failure, if it has it."""
        for path in sorted(os.listdir(DATASET)):
            if not (path.startswith("sample_") and path.endswith(".json")):
                continue
            with open(os.path.join(DATASET, path)) as f:
                data = json.load(f)
            for cases in (data.get("cases") or {}, (data.get("expansion") or {}).get("cases") or {}):
                entry = cases.get(self.name)
                if entry:
                    keys = ("level", "group", "evidence", "cause_seen_in_log", "notes")
                    return json.dumps({k: entry[k] for k in keys if k in entry}, indent=1, ensure_ascii=False)
        return "(the dataset has no entry for this case)"

    def env_packages(self) -> str:
        if not self.env:
            return "(no environment: the host's tools)"
        from tools.auto_repair import build_env
        spec = build_env.load(self.env)
        parts = [f"{key}: {', '.join(map(str, spec[key]))}" for key in ("conda", "tools", "system") if spec.get(key)]
        return "\n".join(parts) or "(none listed)"

    def examples(self, count: int = 3) -> list:
        """Acceptance tests of other cases in the same environment, else any."""
        tests_dir = os.path.dirname(self.test)
        tests = sorted(t for t in os.listdir(tests_dir) if t.endswith(".sh") and t != f"{self.name}.sh")
        same = []
        for t in tests:
            manifest = os.path.join(os.path.dirname(self.dir), t[:-3], "manifest.json")
            try:
                with open(manifest) as f:
                    if json.load(f).get("environment") == self.env:
                        same.append(t)
            except (OSError, ValueError):
                pass
        chosen = (same + [t for t in tests if t not in same])[:count]
        return [os.path.join(tests_dir, t) for t in chosen]


class Tools:
    """What the model can do: read the case, the acceptance tests and the
    environment's description; write and check its draft; finish."""

    def __init__(self, case: Case, draft: str, cfg: dict):
        self.case, self.draft, self.cfg = case, draft, cfg
        self.roots = [os.path.realpath(p) for p in
                      (case.dir, os.path.dirname(case.test),
                       os.path.join(ROOT, "envs", case.env) if case.env else case.dir)]
        base = os.path.dirname(draft)
        self.prepare_draft = os.path.join(base, f"{case.name}.prepare.sh")
        self.assets = os.path.join(base, "assets")            # what the draft prepare script fetched
        self.checked = None      # (test, prepare script) as they last passed check_test
        self.unbuilt_timeout = DEFAULT_UNBUILT_TIMEOUT   # seconds for the run against the unbuilt package

    def _path(self, path: str):
        real = os.path.realpath(path if os.path.isabs(path) else os.path.join(self.case.dir, path))
        if self._own_test(real):
            return None
        if any(real == r or real.startswith(r + os.sep) for r in self.roots):
            return real
        return None

    def _own_test(self, real: str) -> bool:
        """A file of the case's existing test (<case>.sh, its prepare script and
        lock, <case>_* helpers): the model writes the test from the case, not
        from a test it would replace or be compared with."""
        tests_dir = os.path.realpath(os.path.dirname(self.case.test))
        name = os.path.basename(real)
        return (os.path.dirname(real) == tests_dir
                and (name.startswith(self.case.name + ".") or name.startswith(self.case.name + "_")))

    def list_files(self, path: str = ".", max_depth: int = 2) -> str:
        real = self._path(path)
        if not real or not os.path.isdir(real):
            return f"Error: '{path}' is not a directory of the package or of the acceptance tests."
        out = []
        base = real.count(os.sep)
        for top, dirs, files in os.walk(real):
            depth = top.count(os.sep) - base
            dirs[:] = sorted(d for d in dirs if d != ".git") if depth < max_depth else []
            out += [os.path.join(top, d) + "/" for d in dirs] + [os.path.join(top, f) for f in sorted(files)
                                                                  if not self._own_test(os.path.join(top, f))]
            if len(out) > 600:
                out.append("... (more: list a subdirectory)")
                break
        return "\n".join(os.path.relpath(p, real) for p in out[:601]) or "(empty)"

    def search_files(self, path: str, pattern: str, file_glob: str = "") -> str:
        real = self._path(path)
        if not real:
            return f"Error: '{path}' is outside the package and the acceptance tests."
        cmd = ["grep", "-rnE", "-I", "--exclude-dir=.git", pattern, real]
        lines_ok = lambda line: not self._own_test(line.split(":", 1)[0])
        if file_glob:
            cmd[3:3] = [f"--include={file_glob}"]
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=60, errors="replace").stdout
        except subprocess.TimeoutExpired:
            return "Error: the search took more than 60 s; search a subdirectory."
        lines = [line for line in out.splitlines() if lines_ok(line)]
        return "\n".join(lines[:80] + ([f"... ({len(lines) - 80} more)"] if len(lines) > 80 else [])) or "no match"

    def read_file(self, path: str, start_line: int = 1, max_lines: int = 0) -> str:
        real = self._path(path)
        if not real or not os.path.isfile(real):
            return f"Error: '{path}' is not a file of the package, the acceptance tests or the environment."
        with open(real, "rb") as f:
            data = f.read()
        if b"\0" in data[:8192]:
            return f"Error: '{path}' is a binary file."
        lines = data.decode("utf-8", errors="replace").splitlines()
        start = max(start_line, 1) - 1
        end = start + max_lines if max_lines > 0 else len(lines)
        return "\n".join(f"{n}\t{line}" for n, line in enumerate(lines[start:end], start + 1))

    def write_test(self, content: str) -> str:
        with open(self.draft, "w") as f:
            f.write(content if content.endswith("\n") else content + "\n")
        self.checked = None
        return f"Written ({len(content.splitlines())} lines). Run check_test."

    def write_prepare(self, content: str) -> str:
        if not content.strip():
            if os.path.exists(self.prepare_draft):
                os.remove(self.prepare_draft)
            self.checked = None
            return "The prepare script is removed: the test gets no assets."
        with open(self.prepare_draft, "w") as f:
            f.write(content if content.endswith("\n") else content + "\n")
        self.checked = None
        return f"Prepare script written ({len(content.splitlines())} lines). Run check_test."

    def _texts(self) -> tuple:
        prepare = open(self.prepare_draft).read() if os.path.isfile(self.prepare_draft) else None
        return open(self.draft).read(), prepare

    def check_test(self) -> str:
        if not os.path.isfile(self.draft):
            return "Error: no test written yet; call write_test first."
        text, prepare = self._texts()
        out = []
        errors, warnings = static_problems(text)
        for script in [self.draft] + ([self.prepare_draft] if prepare is not None else []):
            syntax = subprocess.run(["bash", "-n", script], capture_output=True, text=True)
            if syntax.returncode:
                errors.insert(0, f"bash -n {os.path.basename(script)}: " + syntax.stderr.strip())
        assets = None
        if prepare is not None:
            from tools.auto_repair.test_assets import digest, run_prepare
            p_errors, p_warnings = prepare_problems(prepare)
            errors += p_errors
            warnings += p_warnings
            ok, message, hosts = run_prepare(self.case.dir, self.cfg, self.prepare_draft, self.assets,
                                             os.path.join(os.path.dirname(self.draft), "prepare-run"))
            if ok:
                assets = self.assets
                out.append(f"The prepare script fetched {len(digest(self.assets))} files from "
                           f"{', '.join(hosts) or 'no host'}. End of its output:\n{message}")
            else:
                errors.append(message)
        passed, output = run_unbuilt(self.case, self.draft, self.cfg, assets, self.unbuilt_timeout)
        if passed is None:
            errors.append(f"the run against the unbuilt package could not start: {output}")
        elif passed:
            errors.append("the test passed against the unbuilt package: it must fail when the build left nothing")
        out.append("Problems:\n" + "\n".join(f"- {e}" for e in errors) if errors else "Problems: none")
        if warnings:
            out.append("Make sure of:\n" + "\n".join(f"- {w}" for w in warnings))
        tail = "\n".join((output or "").splitlines()[-40:])
        out.append("End of the run against the unbuilt package (it must fail, at the first check of what the build "
                   f"left):\n{tail}")
        self.checked = (text, prepare) if not errors else None
        return "\n\n".join(out)

    def finish(self, summary: str) -> str:
        if not os.path.isfile(self.draft) or self.checked != self._texts():
            return "Error: check_test has not passed the current test; fix what it reports and check it again."
        return "OK"


def run_unbuilt(case: Case, draft: str, cfg: dict, assets=None, timeout: int = DEFAULT_UNBUILT_TIMEOUT) -> tuple:
    """Run the draft in the case's build container against the unbuilt,
    read-only package directory, with the assets the draft prepare script
    fetched: (passed, output), passed None when it could not run."""
    from tools.auto_repair import build_env, container
    from tools.auto_repair.acceptance import run_acceptance
    from tools.auto_repair.paths import env_dir
    problem = container.check(cfg, case.env)
    if problem:
        return None, problem
    cache = tempfile.mkdtemp(prefix=f"{case.name}-", dir=os.path.dirname(draft))
    try:
        in_container = {"cfg": cfg, "name": container.name(cfg, case.name, "gentest"), "env_name": case.env,
                        "mounts": [(case.dir, False), (cache, True), (draft, False)]
                                  + ([(assets, False)] if assets else []) + container.framework_mounts(case.env)}
        env = {"BENCH_PACKAGE": case.name, "BENCH_SRC_DIR": case.dir, "BENCH_CACHE_DIR": cache,
               "BENCH_JOBS": str(cfg["script"]["jobs"]), "BENCH_ENV_DIR": env_dir(case.env) if case.env else "",
               **({"BENCH_TEST_ASSETS": assets} if assets else {})}
        return run_acceptance(draft, build_env.env_script(case.env) if case.env else "", case.dir, env,
                              min(timeout, cfg["acceptance_timeout"]), in_container)
    finally:
        shutil.rmtree(cache, ignore_errors=True)


TOOLS = [
    {"name": "list_files", "description": "List the files of a directory of the package or of the acceptance tests.",
     "parameters": {"path": {"type": "string"}, "max_depth": {"type": "integer"}}, "required": ["path"]},
    {"name": "search_files", "description": "grep -rnE a pattern in the package or the acceptance tests.",
     "parameters": {"path": {"type": "string"}, "pattern": {"type": "string"}, "file_glob": {"type": "string"}},
     "required": ["path", "pattern"]},
    {"name": "read_file", "description": "Read a file (a line range with start_line and max_lines).",
     "parameters": {"path": {"type": "string"}, "start_line": {"type": "integer"}, "max_lines": {"type": "integer"}},
     "required": ["path"]},
    {"name": "write_test", "description": "Write the whole acceptance test (replaces the previous version).",
     "parameters": {"content": {"type": "string"}}, "required": ["content"]},
    {"name": "write_prepare", "description": "Write the whole prepare script, which fetches what the test needs "
     "from the network into $BENCH_TEST_ASSETS (empty content removes it).",
     "parameters": {"content": {"type": "string"}}, "required": ["content"]},
    {"name": "check_test", "description": "Check the written test (and prepare script): bash -n, conventions, static "
     "rules, the prepare script's run with network, and the test's run against the unbuilt package, where it must "
     "fail.", "parameters": {}, "required": []},
    {"name": "finish", "description": "End, once check_test reports no problems.",
     "parameters": {"summary": {"type": "string"}}, "required": ["summary"]},
]


def tool_specs() -> list:
    return [{"type": "function", "function": {
        "name": t["name"], "description": t["description"],
        "parameters": {"type": "object", "properties": t["parameters"], "required": t["required"]}}} for t in TOOLS]


def cut(text: str) -> str:
    if len(text) <= MAX_RESULT:
        return text
    return text[:MAX_RESULT] + f"\n... ({len(text) - MAX_RESULT} more characters: read a line range)"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("case")
    parser.add_argument("--model", help="the model that writes the test (default: acceptance.generation.model "
                                        "of bench.yaml, or %s)" % DEFAULT_MODEL)
    parser.add_argument("--rounds", type=int, help="the most model calls (default: acceptance.generation.rounds, "
                                                    "or %d)" % DEFAULT_ROUNDS)
    parser.add_argument("--provider", help="the OpenRouter provider to pin, none for OpenRouter's choice "
                                           "(default: acceptance.generation.provider)")
    parser.add_argument("--temperature", type=float, help="(default: acceptance.generation.temperature, "
                                                          "or the provider's)")
    parser.add_argument("--unbuilt-timeout", type=int, help="seconds for the run against the unbuilt package "
                                                             "(default: acceptance.generation.unbuilt_timeout_seconds, "
                                                             "or %d)" % DEFAULT_UNBUILT_TIMEOUT)
    parser.add_argument("--force", action="store_true", default=None,
                        help="replace an existing acceptance test (default: acceptance.generation.replace)")
    parser.add_argument("--output", help="write the test there instead, e.g. to compare it with an existing one "
                                         "(default: in acceptance.generation.output_dir, or the case's test)")
    args = parser.parse_args()

    from dotenv import load_dotenv
    import openai
    from openai import OpenAI
    from tools.auto_repair.obs_config import load_obs_config
    from tools.auto_repair.log_excerpt import error_excerpt
    from tools.auto_repair.paths import bench_home
    from tools.auto_repair.model_api import with_cache_breakpoints
    load_dotenv(".env")
    case = Case(args.case)
    cfg = load_obs_config()
    gen = cfg.get("acceptance_generation") or {}
    if args.output:
        output = os.path.abspath(args.output)
    elif gen.get("output_dir"):
        out_dir = os.path.join(ROOT, os.path.expanduser(str(gen["output_dir"])))
        os.makedirs(out_dir, exist_ok=True)
        output = os.path.join(out_dir, os.path.basename(case.test))
    else:
        output = case.test
    replace = args.force if args.force is not None else bool(gen.get("replace"))
    if os.path.exists(output) and not replace:
        sys.exit(f"error: {os.path.relpath(output, ROOT)} exists; --force (FORCE=1, or "
                 "acceptance.generation.replace) replaces it, --output (OUT=, or acceptance.generation.output_dir) "
                 "writes elsewhere")
    args.model = args.model or gen.get("model") or DEFAULT_MODEL
    if args.rounds is None:
        args.rounds = int(gen["rounds"]) if gen.get("rounds") not in (None, "") else DEFAULT_ROUNDS
    provider = args.provider if args.provider is not None else gen.get("provider")
    args.provider = None if str(provider or "").lower() in ("", "none") else str(provider)
    temperature = args.temperature if args.temperature is not None else gen.get("temperature")
    args.temperature = None if temperature in (None, "") else float(temperature)
    if args.unbuilt_timeout is None:
        args.unbuilt_timeout = int(gen.get("unbuilt_timeout_seconds") or DEFAULT_UNBUILT_TIMEOUT)
    work = os.path.join(bench_home(), "acceptance-drafts", case.name)
    os.makedirs(work, exist_ok=True)
    draft = os.path.join(work, f"{case.name}.sh")
    tools = Tools(case, draft, cfg)
    tools.unbuilt_timeout = args.unbuilt_timeout

    with open(PROMPT) as f:
        system = f.read().format(
            source_arch=case.source_arch, target_arch=case.target_arch, case_dir=case.dir, case=case.name,
            direction=case.direction, acceptance_dir=os.path.dirname(case.test), env=case.env or "none",
            env_packages=case.env_packages(), timeout=cfg["acceptance_timeout"],
            examples=", ".join(os.path.basename(e) for e in case.examples()))
    with open(os.path.join(case.dir, "log_failed.txt"), errors="replace") as f:
        failure = error_excerpt(f.read())
    user = (f"Write the acceptance test of the case {case.name}.\n\n"
            f"What the dataset records of its failure on {case.target_arch}:\n{case.evidence()}\n\n"
            f"Key lines of its failure log (log_failed.txt):\n{failure}\n\n"
            f"Its package directory:\n{tools.list_files('.', 1)}")
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]

    client = OpenAI(api_key=os.getenv("API_KEY"), base_url=os.getenv("API_BASE_URL") or "https://openrouter.ai/api/v1",
                    timeout=600, max_retries=2)
    cache = args.model.startswith("anthropic/")
    extra_body = {"usage": {"include": True}}
    if args.provider:   # pinned, as llm.provider pins the benchmark's model: no fallback to another
        extra_body["provider"] = {"order": [args.provider], "allow_fallbacks": False}
    sampling = {"temperature": args.temperature} if args.temperature is not None else {}
    usage = {"llm_calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "cached_tokens": 0,
             "cache_write_tokens": 0, "cost_usd": 0.0}
    summary, started = None, time.time()
    print(f"generating the acceptance test of {case.name} with {args.model}"
          f"{' on ' + args.provider if args.provider else ''}"
          f"{f', temperature {args.temperature}' if args.temperature is not None else ''}"
          f", at most {args.rounds} rounds (draft: {draft})", flush=True)
    round_, error = 0, None
    # the log is written however the generation ends: what it cost so far too
    try:
        for round_ in range(1, args.rounds + 1):
            if round_ == args.rounds - 3:
                messages.append({"role": "user", "content": "Three rounds are left: check the test and finish."})
            resp = client.chat.completions.create(
                model=args.model, messages=with_cache_breakpoints(messages) if cache else messages,
                tools=tool_specs(), extra_body=extra_body, **sampling)
            usage["llm_calls"] += 1
            if resp.usage:
                usage["prompt_tokens"] += resp.usage.prompt_tokens or 0
                usage["completion_tokens"] += resp.usage.completion_tokens or 0
                details = getattr(resp.usage, "prompt_tokens_details", None)
                if details is not None:
                    usage["cached_tokens"] += getattr(details, "cached_tokens", 0) or 0
                    usage["cache_write_tokens"] += (getattr(details, "cache_write_tokens", None)
                                                    or (details.model_extra or {}).get("cache_write_tokens") or 0)
                usage["cost_usd"] += float(getattr(resp.usage, "cost", 0) or 0)
            msg = resp.choices[0].message
            calls = msg.tool_calls or []
            messages.append({"role": "assistant", "content": msg.content or "",
                             **({"tool_calls": [c.model_dump() for c in calls]} if calls else {})})
            if not calls:
                messages.append({"role": "user", "content": "Use the tools: write the test, check it, and finish."})
                continue
            for call in calls:
                name = call.function.name
                try:
                    arguments = json.loads(call.function.arguments or "{}")
                    result = getattr(tools, name)(**arguments) if name in {t["name"] for t in TOOLS} \
                        else f"Error: no tool {name}"
                except (TypeError, ValueError) as e:
                    result = f"Error: bad arguments for {name}: {e}"
                print(f"  round {round_}: {name} -> {str(result).splitlines()[0][:100] if result else ''}", flush=True)
                if name == "finish" and result == "OK":
                    summary = arguments.get("summary", "")
                messages.append({"role": "tool", "tool_call_id": call.id, "content": cut(str(result))})
            if summary is not None:
                break
    except openai.APIError as e:
        error = f"{type(e).__name__}: {str(e)[:300]}"
    except KeyboardInterrupt:
        error = "interrupted"

    log_dir = os.path.join(ROOT, "logs", "gen_acceptance")
    os.makedirs(log_dir, exist_ok=True)
    log = os.path.join(log_dir, f"{case.name}-{time.strftime('%Y%m%d-%H%M%S')}.json")
    result = {"case": case.name, "model": args.model, "provider": args.provider, "temperature": args.temperature,
              "max_rounds": args.rounds, "rounds": round_, "minutes": round((time.time() - started) / 60, 1),
              "written": summary is not None, "summary": summary, "error": error, "usage": usage, "draft": draft,
              "messages": messages}
    with open(log, "w") as f:
        json.dump(result, f, indent=1, ensure_ascii=False)
    print(f"\n{usage['llm_calls']} calls, {usage['prompt_tokens']} prompt ({usage['cached_tokens']} from the cache, "
          f"{usage['cache_write_tokens']} written to it) and {usage['completion_tokens']} completion tokens, "
          f"${usage['cost_usd']:.2f}; conversation in {os.path.relpath(log, ROOT)}")
    if error:
        sys.exit(f"no test written: the generation stopped ({error}); draft: {draft}")
    if summary is None:
        sys.exit(f"no test written: the model did not finish with a test that passes the checks (draft: {draft})")
    shutil.copyfile(draft, output)
    os.chmod(output, 0o755)
    fetched = ""
    if os.path.isfile(tools.prepare_draft):
        prepare_out = output[:-3] + ".prepare.sh" if output.endswith(".sh") else output + ".prepare.sh"
        shutil.copyfile(tools.prepare_draft, prepare_out)
        os.chmod(prepare_out, 0o755)
        fetched = f"wrote {os.path.relpath(prepare_out, ROOT)}\n"
        if output == case.test:    # the case's own test: fetch its assets and write the lock
            from tools.auto_repair import test_assets
            ok, message = test_assets.prepare(case.dir, cfg, update_lock=True)
            fetched += ("" if ok else "the assets could not be fetched: ") + message + "\n"
    print(f"{fetched}wrote {os.path.relpath(output, ROOT)}\n\n{summary}\n\n"
          f"Next: check it passes with a correct build on an x86_64 host: dataset/validate_on_x86.sh <workdir> "
          f"{case.name}")


if __name__ == "__main__":
    main()
