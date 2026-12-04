# 🧩 Build-bench: LLM-driven Cross-ISA Build Repair Framework

This repository implements the **Build-bench** framework — an end-to-end evaluation pipeline for large language models (LLMs) to repair software build failures across instruction set architectures (ISA), such as **x86_64 → aarch64** and **aarch64 → x86_64**.

The system enables **autonomous reasoning**, **tool-augmented repair**, and **executable verification** through iterative interactions based on the Model Context Protocol (MCP).
An interactive visualization of all model results (success/failure cases, tool calls, repair iterations) is available at:
👉 **[https://aiops-lab-nku.github.io/Build-bench/](https://aiops-lab-nku.github.io/Build-bench/)**

**This fork** ports the framework to **x86_64 ↔ ppc64le** and runs it on an IBM
Power9 build host. On top of the original it adds a local build backend,
build-recipe cases for packages that are not RPM packages or are too large
for OBS (jaxlib and TensorFlow, built with Bazel), acceptance tests that check that the built
software works, a sandboxed experiment tool for the model, a leak check, and
`make` commands to run and inspect the benchmark. The
[tutorial](docs/TUTORIAL.md) walks through installing it, running a benchmark
and adding a case; `MODIFICATIONS.md` lists every change and why. This repository,
[llm-pt-ibm/Build-bench](https://github.com/llm-pt-ibm/Build-bench), is a
GitHub fork of [zcyyc/Build-bench](https://github.com/zcyyc/Build-bench): the
original framework is its history up to `ccd324d`, the port to ppc64le is on
`main`, and the work since is on `improvements`. Run results are not part of
the repository.

---

## 🌐 Overview

<p align="center">
  <img src="images/framework.png" alt="Build-bench Framework" width="85%">
</p>

For every case, Build-bench:
1. Copies the failed package (sources, spec or build recipe, failure log) into a workspace;
2. Lets the LLM diagnose the failure and change the package with its tools;
3. Builds the package on the target architecture: on OBS, locally with `osc build`, or with the case's `build.sh`;
4. Runs the case's acceptance test on a successful build (did the built software work?);
5. Repeats with the new log until it succeeds or the attempts run out.

---

## ⚡ Quick start

The build host needs:
- Python 3.11 or newer, with the framework's packages (see Installation);
- Docker, with the user in the `docker` group (required): builds, acceptance tests and the model's commands of build-recipe cases always run in its containers;
- conda (Miniforge), with which `make setup-env` makes the build environments;
- the key of an OpenAI-compatible API (e.g. OpenRouter), or a model server of your own (see Local models);
- for RPM cases only, an OBS account or a local osc worker.

A first run, of the n1 suite (the 13 cases of the first difficulty level) on the Power9:

```bash
git clone -b improvements https://github.com/llm-pt-ibm/Build-bench.git build-bench
cd build-bench
pip install -r requirements-ppc64le.txt   # in a Python 3.11 environment
cat > .env <<'EOF'
API_KEY=<your OpenRouter key>
API_BASE_URL=https://openrouter.ai/api/v1
EOF
for e in c-power9 gui-power9 rust-power9 tools-power9 lpm-power9; do
  make setup-env ENV=$e           # the build environments of the n1 suite, once per machine
done
for c in $(python -c "import yaml; print(*yaml.safe_load(open('bench.yaml'))['suites']['n1'])"); do
  make fetch CASE=$c && make check-case CASE=$c   # the sources (not in git); ends with "ready to run"
done
make run SUITE=n1 LABEL=first     # in the background, with the model of bench.yaml
make watch                        # the live dashboard (Ctrl-C stops watching, not the run)
make summary                      # the results and their cost, once the run ends
```

The [tutorial](docs/TUTORIAL.md) explains each step; the sections below are
the reference.

---

## ✍️ Files you write

Everything the framework knows about a machine, a run or a case comes from
these files:

| File | What it holds | Who makes it |
|---|---|---|
| `.env` | `API_KEY`, `API_BASE_URL`; `OBS_USER`, `OBS_PASSWORD` for RPM cases | you, on every machine (git ignores it) |
| `local.mk` (optional) | `PY`, the framework's Python, and `BENCH_HOME` | you, when `python3` on the PATH is not that Python |
| `bench.yaml` | the run: architectures, cases, model, repair loop, builds | in git: edit it, or override it with make variables |
| `envs/<environment>/env.yaml` | a build environment: conda, system and pip packages, Bazel, wheels | `make new-env` or `make new-case` start it; you complete it |
| `data/<direction>/<case>/build.sh` | the build as upstream runs it on the source architecture, with no fix for the target | `make new-case` starts it; you complete it |
| `acceptance/<direction>/<case>.sh` | the check that what the build made works | `make new-case` starts it; you complete it, or `make gen-acceptance` has a model write it |
| `acceptance/<direction>/<case>.prepare.sh` (optional) | what the test needs from the network (a test framework, test data), fetched once into its assets | you, or `make gen-acceptance` |
| `acceptance/<direction>/<case>/<case>-acceptance.spec` | the same for an RPM case on OBS: a test package | you |

The rest is generated: `manifest.json` and the case's `.gitignore` by
`make new-case`, the sources by `make new-case` and `make fetch`,
`log_failed.txt` (the original failure) by `make baseline`, and
`envs/<environment>/build.lock` and `tools.lock` by `make setup-env`, and
`acceptance/<direction>/<case>.assets.lock` by `make prepare-test` (commit
them). jaxlib and TensorFlow have all their files in the repository but the
sources.

---

## ⚙️ Installation

```bash
git clone -b improvements https://github.com/llm-pt-ibm/Build-bench.git build-bench
cd build-bench
uv sync                                   # x86_64/aarch64
# ppc64le (no uv wheels): a Python 3.11 environment, then
pip install -r requirements-ppc64le.txt   # on the Power9: conda env build_bench
```

`.env` (never committed) holds the model's API and the OBS account;
everything else is set in `bench.yaml`, which `.env` never overrides:

| Variable | Meaning |
|---|---|
| `API_BASE_URL`, `API_KEY` | the model's API, the same way for OpenRouter (`https://openrouter.ai/api/v1` and its key) and for a server of your own (its address; `API_KEY` empty when it needs no key) |
| `OBS_USER`, `OBS_PASSWORD` | OBS account (OBS backend and local worker) |

The framework runs as a normal user and changes nothing on the host. What it
keeps outside the repository goes to `BENCH_HOME` (default
`~/.local/share/build-bench`): the build environments (`envs/`), Bazel
compiled from its sources (`bazel/<version>/`), the build directories of
build-recipe cases (`stage/`, with the caches that later builds reuse) and the
local osc worker (`obs-worker/`); the config can place them elsewhere
(`build.script.stage_root`, `build.local.worker_root`), with `~` and
`${VARIABLES}` in its paths. The container images are in Docker's
storage.

Settings of one machine for make go to `local.mk`, which git ignores and make
reads only when it exists:

```make
PY = /root/miniforge3/envs/build_bench/bin/python   # the framework's Python
BENCH_HOME = /data/bench                            # instead of ~/.local/share/build-bench
export CONDA = /opt/miniforge3/bin/conda            # conda for make setup-env, if not on the PATH or in ~/miniforge3
```

With `PY` set, the make commands need no `conda activate`: a run's processes
use the Python that started it. Commands run without make (`python
dataset/...`, `pip`) still use the PATH's.

---

## 🧱 Build environments

A build-recipe case names a build environment: what an x86_64 build host gets
from upstream binaries and a ppc64le one lacks. An environment is one file,
`envs/<name>/env.yaml`, for any package and build system, e.g.

```yaml
conda: [python=3.12, clang=17.0.6, clangxx=17.0.6]   # the build environment
tools: [openjdk=21, zip, unzip, patch, git]          # a separate one, for tools whose dependencies conflict
bazel: 7.7.0                                         # compiled from its sources once, shared by the environments
wheels: [numpy==2.1.3]                               # Python wheels PyPI lacks for this architecture
test_pip: [numpy, pytest==9.1.1]                     # what the acceptance test imports (it has no network)
```

`envs/env.example.yaml` explains every key (also `channels`, `system`, `env`,
`setup`, `build_pip`), with the conda packages of other build systems, and
`make new-env ENV=<name>` copies it to `envs/<name>/env.yaml`; `make
new-case` writes one for the build system of a case.

```bash
make setup-env ENV=tf-power9   # conda (Miniforge) needed; BAZEL_BINARY=, WHEELS_FROM= reuse builds
make check-env ENV=tf-power9   # load it as a build does and show what it provides
```

`make setup-env` makes the environment once, in `BENCH_HOME/envs/<name>`
(`tools/auto_repair/build_env.py`), and builds its container image. The
first setup writes `envs/<name>/build.lock` and `tools.lock`, the exact
packages conda chose, which later setups install: commit them with
`env.yaml`. Builds load the environment with `scripts/script_worker/env.sh`,
which exports `PATH`, `LD_LIBRARY_PATH`, `PYTHON`, `TEST_PYTHON`, `CLANG`,
`BAZEL`, `JAVA_HOME`, `LOCAL_WHEELS` and the variables of `env` (an
`envs/<name>.sh` replaces it for an environment that needs more).
`env.json` records the environment's versions and checksums, and every
result its id.

---

## 🐳 Containers and network

The builds, acceptance tests and `run_command_tool` commands of build-recipe
cases run in containers of the environment's image, `build-bench-<name>`,
built from `envs/Containerfile` (the system part of the build host: glibc,
headers, binutils, plus env.yaml's `system`; `envs/<name>/Containerfile`
replaces it). Only what is mounted is there, at the same paths as on the
host: the build copy, its caches and the build environment. The containers
are Docker's, the only runtime: nothing of a build-recipe case runs on the
host itself.

```yaml
build:
  container:
    build_network: log     # log (default): any host, every connection logged; host or none
    # cpus: 32, memory: 64g, pids_limit: 4096   (default -1: no limit beyond the host's)
```

The containers run as the user (`--user`), so what they write in the mounts
is the user's; the `docker` group the user needs is root-equivalent. The
image's base is pinned by digest, and every result records the image it ran
with. A config of an older version with `runtime: auto` or `docker` still
works; `runtime: none` or `podman` stops the run with a message.

**The build's network.** A build container has no network of its own: it
reaches any host through a proxy of the framework on a socket mounted into it
(`tools/auto_repair/net_proxy.py`), which Bazel, pip, git and curl use as
`http_proxy`/`https_proxy`. Nothing is blocked, so a case needs no list of
hosts; the proxy logs every connection to `<stage>/<package>/run/network.log`
(for HTTPS the host, not the path), and each result records the hosts its
builds reached. Acceptance tests and `run_command_tool` have no network: what
a test needs from the network comes from its prepare script (Cases, Test
assets).

**Build backends of RPM packages** (`build.backend` in `bench.yaml`):
- **OBS** (`obs`): the OBS account above; `dataset/setup_obs.py` creates the packages in your OBS project.
- **local** (`local`): `osc build` in a local openSUSE chroot, created by `scripts/local_worker/setup.sh`, against the openSUSE:Factory port of the target architecture (`build.local.project` names another).

Cases with a `build.sh` always build on the build host, in their
environment's container, whatever `build.backend` says.

---

## 🚀 Running the Framework

### With make
Everything a run uses is set in `bench.yaml`, the config (see Config
below); the settings of the run can be overridden on the command line. The
commands run on the build host.

| `bench.yaml` | make variable | |
|---|---|---|
| `label`, `repeats` | `LABEL`, `REPEATS` | runs are archived as `<label>_1` … `<label>_<repeats>` |
| `suite`, `suites` | `SUITE` | the cases to run: `suite` names one of the lists of `suites` (`n1` to `n4`, the cases by difficulty level, and `levels`, all 55), which you can edit or add to |
| `model`, `provider` | `MODEL`, `PROVIDER` | model and pinned OpenRouter provider |
| `llm.max_build_attempts` | `ATTEMPTS` | build attempts per package |
| `temperature` | `TEMPERATURE` | sampling temperature |
| `llm.max_context_chars` | `CONTEXT_CHARS` | size of the conversation the model gets, e.g. a local model's window (see Local models) |
| | `CONFIG` | another config file, e.g. a copy of `bench.yaml` |

```bash
make                      # list the commands
make run                  # start the config's run in the background
make run LABEL=run31 ATTEMPTS=6 MODEL=deepseek/deepseek-v4.1-flash
make run SUITE=n2 LABEL=n2run    # the cases of suites.n2
make status               # the dashboard, once
make watch                # the live dashboard (Ctrl-C stops watching only)
make stop                 # stop the run, its builds and experiments; archive it as <run>_stopped (or _stopped2…)
make resume FROM=run29_v41flash_scratch_12att_1 ATTEMPTS=3
make summary              # archived runs, results and total cost (KEY=1: API key usage)
make transcript RUN=run29_v41flash_scratch_12att_1 [ATTEMPT=6 REASONING=1 TOOL=... GREP=...]
make leaks                # look for the answer within the model's reach
make new-case CASE=<name> SOURCE=<url of an archive> [ENV=<environment>]
make fetch CASE=<name>    # the sources of a case again, e.g. after a clone
make baseline CASE=<name> # the original failure of a case: log_failed.txt
make gen-acceptance CASE=<name> [MODEL=<model>] [OUT=<file>]   # a strong model writes its acceptance test
make prepare-test [CASE=<name>] [UPDATE=1]   # fetch what acceptance tests need from the network, once
make check-case CASE=<name>
make new-env ENV=<name>   # a build environment from envs/env.example.yaml
make test
```

`make watch` is a live dashboard of the run in the terminal: the packages
done and to do, the current package's attempt and round, how each attempt
ended, the build (with Bazel's progress) and the acceptance test in progress,
what the model is doing and its latest reasoning, the recent tool calls and
the cost so far. Watch it from another machine with
`ssh -t <build host> 'cd <repository> && make watch'`, or through a
mount of the repository (it only reads files; commands that act on a run
refuse to work away from its host).

Only one run can be active (`.bench/active.json`). A run does not start over
the files an interrupted one left (`make archive NAME=<run>_stopped`), nor
when the leak check finds the answer within the model's reach (ALLOW_LEAKS=1
overrides). Results are written after every attempt, so a stopped run can be
continued from its last finished attempt. Background runs log to
`logs/<label>.log`. A run reads a copy of `bench.yaml` taken when it starts
(kept with its logs as `config.yaml`): the file can be edited for the next
run in the meantime.

### Local models
Any server with an OpenAI-compatible API works: Ollama, vLLM, llama.cpp's
`llama-server`. Start it with tool calling and a large context window, point
`.env` at it as for OpenRouter, and set `model` and `llm.max_context_chars`
in `bench.yaml` (or `MODEL` and `CONTEXT_CHARS`):

```bash
OLLAMA_CONTEXT_LENGTH=65536 ollama serve &      # Ollama's default window is small and cuts prompts silently
ollama pull qwen3-coder:30b
# .env: API_BASE_URL=http://127.0.0.1:11434/v1, and API_KEY empty (or the server's key)
make run MODEL=qwen3-coder:30b PROVIDER=none CONTEXT_CHARS=180000 LABEL=local1
```

vLLM: `vllm serve <model> --max-model-len 65536 --enable-auto-tool-choice
--tool-call-parser <parser>`; llama.cpp: `llama-server -m <model.gguf> --jinja
-c 65536`. To go back to OpenRouter, put its address and key back in `.env`;
`make run` refuses an OpenRouter key (`sk-or-...`) for another server, so
that the key never reaches it. `llm.max_context_chars` (`CONTEXT_CHARS`) keeps the
conversation within the server's window, at about 3.5 characters per token
(65,536 tokens: about 180,000 characters, leaving room for the system prompt
and the reply); beyond it the oldest tool results are shortened, at once down to
80% of it, so that the conversation's start, which the prompt cache of the API
or of a local server holds, changes only now and then. `make run` checks that a
server other than OpenRouter answers and serves the model before starting; `LLM_TIMEOUT` (or
`llm.request_timeout`) sets how long a reply may take: 600 s for an API, 1800 s
for a local server by default. A call that fails is retried after a wait,
and the log says so. Results record
the server in `run.api_base` and `run.local_model`; their cost is $0.

When the server's tool parser does not know the model's format, the tool
calls arrive as text; the client takes them from the text (Hermes/Qwen,
Qwen3-Coder, GLM, Mistral, Llama, DeepSeek and gpt-oss formats, or a reply
that is only JSON calls) and counts them in `usage.text_tool_calls`
(`llm.text_tool_calls: false` or `BENCH_TEXT_TOOL_CALLS=0` turns this off).

### Prompt caching
Claude models cache a conversation's prefix only up to the breakpoints a
request marks; the client marks them (the system prompt and the latest
inputs) for `anthropic/` and `claude` models, so each round reads the
conversation so far from the cache at a tenth of the price. DeepSeek, OpenAI
and Gemini models cache by themselves. `llm.prompt_cache` (or
`BENCH_PROMPT_CACHE`): `auto` (default), `on` (every model), `off`. Results
count `cached_tokens` and `cache_write_tokens`.

### Directly
```bash
BENCH_PACKAGES=jaxlib BENCH_MAX_ATTEMPTS=12 python client.py
scripts/run_repeats.sh <label> <n> [config]   # n runs, each archived in its own directory
```
`client.py` reads `bench.yaml` (`BENCH_CONFIG` names another file) and
these settings of the environment: `BENCH_PACKAGES` (comma-separated),
`BENCH_MAX_ATTEMPTS`, `LLM_MODEL`, `OPENROUTER_PROVIDER`, `LLM_TEMPERATURE`,
`BENCH_RESUME_FROM` and `BENCH_RESUME_WORKSPACE` (continue a run),
`BENCH_BUILD_BACKEND`, `BENCH_FINAL_NEWLINE`. The Patch Generation strategy
of the original (`client_patch.py`) takes its paths from `bench.yaml` but has
none of the other changes.

---

## 🗂️ Config

One file, `bench.yaml`, holds everything a run uses: the source and target
architectures, the cases to run, the model, the options of the repair loop
and the builds ([Most used config options](docs/TUTORIAL.md#most-used-config-options)
says what they do). What the file does not choose follows from the two
architectures:

| | |
|---|---|
| cases | `data/<source_arch>_to_<target_arch>/<package>/` (`cases_dir` moves them) |
| acceptance tests | `acceptance/<source_arch>_to_<target_arch>/<package>.sh` |
| results and logs | `result_text_res/<source_arch>_to_<target_arch>/<run>/`, `result_log_res/…/<run>/` |
| workspaces | `temp_workspace/<package>/` |
| OBS repository and architecture | the target architecture (`obs.repository`, `obs.project` and `obs.api_url` override them) |
| local builds | against the openSUSE:Factory port of the target architecture (`build.local.project`) |

`aarch64.yaml` is the x86_64 → aarch64 experiment on OBS (`make run
CONFIG=aarch64.yaml`): the paper's budget (3 attempts of 20 rounds) with the
framework's other settings, and the suite `pilot`, 15 RPM cases of
openSUSE:Factory with acceptance test packages. They are 20 drawn at random
(seed 20261109) from the 49 Factory candidates without multibuild flavors or
sources over 500 MiB, less the 5 whose failure did not hold in the project
(`dataset/triage_x86_64_to_aarch64.json`).

The other direction is `source_arch: ppc64le` and `target_arch: x86_64`; the
original's case study is `target_arch: aarch64` with
`cases_dir: data/case_study/x86_succeed_pro` and `obs: {repository: arm}`.

**What the framework tells the model** during a repair, besides the build
results (none of it hints at a fix; 0 or `false` turns it off):

| `llm.` | |
|---|---|
| `carry_notes_chars` | the next attempt starts with what the model wrote in the previous one (its notes), up to this many characters: what it found out is not lost when it made no edit |
| `round_notices` | when half and a quarter of an attempt's rounds are left (30 and 15 of 60), so it applies its fix in time |
| `build_drought_note` | after a quarter of an attempt's rounds without a change or a build (15 of 60), to build its hypothesis |
| `repeated_failure_note` | when a build failed the same way as the previous one: the change since then did not affect the failure |

The paper's setup is `max_build_attempts: 3`, `max_tool_rounds: 20`,
`extra_tools: false`, and all four off; a run without the notes (an ablation) is
`carry_notes_chars: 0`.

---

## 📦 Cases

A case is a directory `data/<direction>/<package>/` that is copied into the
model's workspace at the start of a run:

- **RPM package** (a `.spec`): sources and patches from openSUSE, `log_failed.txt` from OBS and `manifest.json` with their origin (and the `srcmd5` of the sources). `python dataset/fetch_package.py <package> <direction>` fetches one.
- **Build recipe** (a `build.sh`, no `.spec`): the sources, `build.sh`, `manifest.json` naming its build environment (`envs/<environment>/env.yaml`, which the model cannot change) and `log_failed.txt`, the original failure.

RPM cases come from openSUSE's own builds, in three steps:

```bash
python dataset/find_candidates.py x86_64 aarch64                 # candidates of both directions: dataset/candidates.json
python dataset/fetch_package.py <package> x86_64_to_aarch64      # sources and failing log: data/x86_64_to_aarch64/<package>/
BENCH_CONFIG=aarch64.yaml python dataset/setup_obs.py            # build them in your OBS project, keep those that fail there
```

A candidate builds on one architecture and fails on the other from the same
sources: `openSUSE:Factory` against its port of the other architecture, and
the Tumbleweed repositories of the devel projects in
`dataset/devel_projects.txt`. `setup_obs.py` uploads the cases to the
config's OBS project (repositories that rebuild a package only when its own
sources change, and stop a build after 15 minutes without output), builds each
on both architectures, builds the ones that fail on the target once more
(`--once a,b` skips that for slow builds) and keeps a case only when it builds
on the source, fails on the target and never built on the target there; it
can be run again, and keeps what is uploaded already.
`BENCH_CONFIG=<config> python dataset/validate_acceptance.py` builds the
acceptance test packages on the source architecture, against a working build
of each package: a test must pass there.

A build-recipe case takes a few commands; the TensorFlow case was made with:

```bash
make new-case CASE=tensorflow ENV=tf-power9 SOURCE=https://github.com/tensorflow/tensorflow/archive/refs/tags/v2.21.0.tar.gz
make baseline CASE=tensorflow     # builds it as it is: log_failed.txt
make check-case CASE=tensorflow
```

`make new-case` downloads and unpacks the sources (`.tar.gz`, `.tar.xz`,
`.tar.bz2` or `.zip`; on GitHub `.../archive/refs/tags/<tag>.tar.gz` or
`.../archive/<commit>.tar.gz`), records them in `manifest.json` and in the
case's `.gitignore` (`make fetch` downloads them again), and writes for the
build system it finds (Bazel, Python, CMake, Meson, autotools, Cargo, Go,
make) a `build.sh`, an acceptance test and, unless `ENV=` names an environment
that exists, `envs/<case>/env.yaml` (then `make setup-env`). Adjust `build.sh`
to the build as upstream runs it on the source architecture, without fixes
for the target, and the test to what the package must do. More than one
source: `SOURCE="<url> <dir>=<url>"`; `build.sh` builds the first. The
original failure must be one of the target architecture: `make check-case`
shows the last line of `log_failed.txt`.

**Acceptance tests** (`acceptance/<direction>/<package>.sh`) run after every
successful build; a build only counts when its test passes. The model can
read them, not change them. jaxlib's installs the wheel in a clean Python and
runs numerical checks and 1528 tests of JAX's own suite; TensorFlow's checks
float32, float64, float16, bfloat16 and int8 (also XLA-compiled), gradients
and a Keras training against NumPy.

**Acceptance tests written by a model.** After `make baseline`, `make
gen-acceptance CASE=<name>` has a strong model write the test of a
build-recipe case; `acceptance.generation` in `bench.yaml` sets the model
(`anthropic/claude-opus-5.5`), its provider and temperature, the most rounds
(40), the time of the run against the unbuilt package (600 s), and where the
test goes (`replace`, `output_dir`); `MODEL=`, `PROVIDER=`, `TEMPERATURE=`,
`ROUNDS=`, `UNBUILT_TIMEOUT=`, `FORCE=1` and `OUT=` override them. It reads the case (sources, `build.sh`,
`log_failed.txt`, what the dataset records of the
failure, tests of other cases in the same environment) through tools that
reach only those and write only its draft, in `$BENCH_HOME/acceptance-drafts/`.
No working build on the target exists yet (the models under evaluation make
it), so the test is checked as far as it can be: `bash -n`, the conventions,
rules taken from tests that broke (no network or services, a project's tools
run from its directory, a runner that finds no tests fails, nothing that
holds on the source architecture only) and a run against the unbuilt case,
where it must fail. The test is written only when the model finishes with
one that passes these checks; `logs/gen_acceptance/` keeps the conversation
and its cost. Then check on an x86_64 host that it passes with a correct
build: `dataset/validate_on_x86.sh <workdir> <case>`. `OUT=<file>` writes the
test elsewhere (to compare it with an existing one), `FORCE=1` replaces one.
When the test needs something from the network, the model writes the prepare
script too.

**Test assets.** An acceptance test has no network, so that its verdict is
the same on any host and at any time. What it needs that the build does not
leave (the sources of a test framework, test data, a root file system) comes
from the case's `acceptance/<direction>/<case>.prepare.sh`: `make prepare-test
CASE=<name>` runs it once, in the case's environment with the builds' network
(every connection logged), into `$BENCH_HOME/test-assets/<direction>/<case>`,
outside the model's reach; the test gets it read-only as `$BENCH_TEST_ASSETS`.
The sha256 of every file fetched goes to
`acceptance/<direction>/<case>.assets.lock` (commit it): on another host,
`make prepare-test` must fetch the same files, or it fails, so the script must
fetch fixed versions (a tag, a commit), never the latest; `UPDATE=1` writes the
lock again after a change of the script. Without `CASE`, it fetches for every
case of the suite that has a prepare script. `make check-case` checks the
assets against the lock, `make run` refuses to start without them, and the
leak check also looks there for a built copy of the package.

**Acceptance tests of RPM cases on OBS** are test packages:
`acceptance/<direction>/<package>/` holds `<package>-acceptance.spec` and its
sources. After every successful build of the package, the test package builds
in the same OBS project and repository; it installs the package
(`BuildRequires`) and checks in `%build` that it works, and the build counts
only when the test package builds too. The framework gives it
`expected-disturl`, the DISTURL of the build under test, which the test
compares with `rpm -q --qf '%{DISTURL}'` of the installed package, so that an
older build of the distribution is never the one tested.

**What `build.sh` and the test get.** `build.sh` runs from the case's
directory, in a container of its environment, and the build passes when it
exits with 0. Besides the environment's variables (`PYTHON`, `CLANG`,
`BAZEL`, `JAVA_HOME`, `LOCAL_WHEELS`, ...), it gets `BENCH_CACHE_DIR` (build
state kept across the builds of a run, cleared when a run starts),
`BENCH_SHARED_CACHE_DIR` (caches kept across runs, e.g. Bazel's disk and
repository caches) and `BENCH_JOBS` (parallel jobs). The acceptance test runs
with no network after every build that passes, and passes when it exits with
0 within `acceptance.timeout_seconds` (3600 by default); it gets
`BENCH_SRC_DIR` (the build copy, as the build left it), `BENCH_CACHE_DIR`
(scratch space), `TEST_PYTHON` (the test environment's Python),
`BENCH_PACKAGE` and, when the case has a prepare script, `BENCH_TEST_ASSETS`. Without a test, any build that finishes counts as a success
(`make check-case` warns). `jaxlib.sh` and `tensorflow.sh` are complete
examples.

A case needs no known fix: the framework tries any package. `make
check-case` checks a case before its first run, and the leak check refuses a
run when a built or installed copy of the package is within the model's
reach.

---

## 🧰 Model tools

File structure and content, `search_files_tool`, `replace_in_file_tool` and
`modify_file_tool` (patch files are checked, and the history of every edit is
kept for the next attempts), archive extraction and compression, upload and
build check. With build recipes the model can also read the dependency
sources the build downloaded (its build cache), and run short commands with
`run_command_tool` (e.g. a single failing test, or a small C program that
reproduces a compiler bug). Each command runs in a container of the build
environment's image: only the
package and the build cache (read-only), the build environment and a scratch
directory are there, with no network and no capability left.

`search_files_tool`, `replace_in_file_tool` and `run_command_tool` are this
framework's additions to the paper's seven tools: `llm.extra_tools: true`
gives them to the model, `false` leaves it the paper's tools only.

---

## 📈 Results

For every run, `result_text_res/<source>_to_<target>/<run>/` holds
`<package>_result.json` (success, attempt, cost, tokens, timing, one summary
per attempt, the run's git commit and settings, leak check findings) and
`result_log_res/<source>_to_<target>/<run>/` the log, the conversation of
every attempt (`<package>_attempt<N>_messages.json`, with the model's
reasoning), the diff log of its edits and `config.yaml`, the copy of
`bench.yaml` the run used. `make summary` and
`make transcript` read them. They stay on the machine that ran the benchmark:
git ignores both directories.

---

## 🩺 When `make run` refuses

`make run` checks the machine before it starts and stops with a message that
says what is missing:

| Message | What to do |
|---|---|
| `run <label> is active` | one run at a time: wait, or `make stop` |
| `run directories <label>_1 exist already` | choose another `LABEL` |
| `an interrupted run left these files` | `make archive NAME=<label>_1_stopped` |
| `build environment <env> of <case> is not set up`, `no image build-bench-<env>` | `make setup-env ENV=<env>` |
| `docker not found`, `docker cannot be used` | install Docker and add the user to the `docker` group (log in again): build-recipe cases need it |
| `build.container.runtime ...: ... always run in Docker` | remove `runtime` from the config's `build.container` |
| `no API_BASE_URL in .env`, `no API_KEY in .env` | create `.env` (see Files you write) |
| `API_KEY in .env is an OpenRouter key` | `API_BASE_URL` names another server: set `API_KEY` to its key, or leave it empty |
| `no suite`, `no suite <name>` | set `suite` (or `SUITE`) to one of the config's `suites` |
| `llm.extra_tools is true or false now` | replace the list with `true` (the three extra tools) or `false` |
| `packages`, `PACKAGES`, `base_url`, `BASE_URL`: `no longer read` | settings of an older version: put the cases in a suite, and the model's address and key in `.env` |
| `no model server answers at <url>`, `<url> does not serve <model>` | start the server, or pull the model on it |
| `<case>: the test's assets are not fetched on this host`, `no ... assets.lock`, `... changed since the assets were fetched` | `make prepare-test CASE=<case>` |
| `the model could read the answer` | move the built copy out of the model's reach or hide it (`build.script.experiment_hide`); `ALLOW_LEAKS=1` starts anyway |
| `this host (...) is not the build host`, `run <label> runs on <host>` | run the command on the build host |

`make check-case` lists what a case still lacks the same way (OK, WARN, FAIL,
with what to do), and `make setup-env` says when it cannot find conda
(`CONDA=` in `local.mk`). The tutorial's
[Common problems](docs/TUTORIAL.md#common-problems) has more, such as Docker's
DNS.

---

## 🧪 Tests

`make test` runs `tests/test_helpers.py` (patch check, log excerpt, build
backends, acceptance tests on OBS, resume, run settings, config, leak check, cases, the network proxy,
tool calls written as text; builds, acceptance tests and `run_command_tool`
in Docker containers when Docker has the base image, e.g. after
`docker pull registry.access.redhat.com/ubi8/ubi:8.9`, or `BENCH_TEST_IMAGE`
names another image with bash) and
`tests/test_offline.py` (the tools through MCP with a scripted model), and
`tests/test_gen_acceptance.py` (the checks and tools of `make gen-acceptance`,
and the test assets' lock).
They write only to temporary directories.

---

## 📂 Directory Structure

```
.
├── bench.yaml, Makefile          # the config and the commands
├── .env, local.mk                # credentials and this machine's settings (not in git)
├── client.py, server.py          # MCP client (repair loop) and server (tools)
├── prompts/                      # system prompts (RPM cases, build recipes)
├── tools/auto_repair/            # build backends, acceptance tests, sandbox, leak check, log excerpt
├── data/<direction>/<package>/   # cases
├── acceptance/<direction>/       # acceptance tests
├── envs/                         # build environments (env.yaml, locks) and the default Containerfile
├── dataset/                      # fetching, baselines, case tools
├── scripts/                      # bench.py, run_repeats.sh, watch_run.py, transcript.py, workers
├── tests/
├── docs/TUTORIAL.md              # installing, running a benchmark, adding a case
├── result_text_res/, result_log_res/   # runs, per direction (<source>_to_<target>/<run>/), not in git
├── temp_workspace/, .bench/, logs/     # the model's workspaces, the active run, background logs (not in git)
└── MODIFICATIONS.md              # every change relative to the original
```

## 📊 Data and Case Study

The folder data/case_study/ provides example build results (e.g., x86→ARM full repair) used in Section 5 of the paper for qualitative analysis.
