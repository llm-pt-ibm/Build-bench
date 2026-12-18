# Candidate cases (x86_64 to ppc64le)

Software that builds on x86_64 and fails on ppc64le for a reason of the
architecture, as candidates for build-recipe cases (`make new-case` from the
project's own sources; no OBS needed). Grouped by how hard the repair is likely
to be.

- **(C) confirmed**: a ppc64le build log shows the failure and its cause.
- **(P) probable**: indirect evidence only. Run `make new-case` and
  `make baseline` before adding it: a newer upstream release may build already
  (bwa 0.7.19 has a scalar fallback for its SSE code, and passed).
- **case**: already a case in `data/x86_64_to_ppc64le/`.
- **reserve**: a case directory with its baseline (`make new-case`, `make
  baseline`), kept for a level that needs one, without an acceptance test or a
  reference port yet (`expansion.reserves` in the dataset).

Sources, as of 2026-11-03:
- openSUSE Factory: the packages that succeed on x86_64 and fail on
  ppc64le (`dataset/find_candidates.py`), 190 of them, classified by the end
  of their ppc64le build log (`api.opensuse.org/public/build/openSUSE:Factory:PowerPC/standard/ppc64le/<package>/_log`);
- Debian sid: the 54 source packages that build-depend on `libsimde-dev`
  (x86 intrinsics that need SIMDe off x86), and the 283 whose Architecture
  field names amd64 or arm64 but not ppc64el
  (`deb.debian.org/debian/dists/sid/main/source/Sources.xz`).

## The evaluation sample (2026-11-13)

`dataset/sample_x86_64_to_ppc64le.json` holds the 28 cases of the evaluation
(33 until python-PySDL2 left on 2026-11-26, and 32 until four more left on
2026-12-04, below; `bench.yaml` runs them,
with the expansion's, by level: suites `n1` to `n4`), all from OBS (Factory and its devel
projects, 293 candidates on 2026-11-12), chosen for the variety of the cause
among the failures of `%build` or `%check` whose last build takes at most 20
min (deal.II, 40). Each one's baseline (`log_failed.txt`) reproduces on
ppc64le the failure of its OBS log; for each one the json gives the group, the
evidence, the OBS revision, the sources (upstream at the version that failed,
vendored dependencies from OBS) and the environment. Report results per group:
the sample is not random. The 10 cases of the tables below are apart from it.

| Group | Cases |
|---|---|
| system and CPU behavior tests | 5 |
| x86 compiler flags | 5 |
| architecture detection and Linux headers | 5 |
| Go build tags and generated code | 5 |
| x86 SIMD (and PowerPC vector code) | 4 |
| types and ABI | 3 |
| Rust crates without ppc64le | 3 |
| assembly and low-level code | 2 |

Of the 51 candidates made into cases, 33 reproduced: 27 of the 30 whose build
fails on OBS, 6 of the 21 whose tests fail. A test failure on OBS depends on
the distribution's flags and library versions more than a recipe of the
upstream sources reproduces (`dropped` in the json says why for each);
`not_built` lists the 11 candidates left, nearly all failing tests. iprange's
failing test may come from the container (no user name for its uid): check it
on x86_64 before counting it.

## Difficulty levels and the expansion to 60 cases (2026-11-18)

Each case of the sample has a `level` in the json, by the size and nature of
its least valid fix (`levels` in the json gives the criteria): N1, one spot the
error names (a flag, a list of architectures); N2, a localized change that needs
one fact of ppc64le or a workaround; N3, several files, vendored code (or the
version of a dependency that lacks ppc64le), or ppc64le added to a build
system; N4, a port of architecture-specific code (assembly, VSX, system call
tables), generated code, or a cause outside the package that the fix must work
around. The levels were checked against the reference ports on 2026-11-26,
and again on 2026-12-16 after 43 ports were written again (below). The
sample's 33 were classified after the run
`sample_streamlake_3x20_1` (N1 7, N2 10, N3 10, N4 6), so not blindly.

`expansion` in the json lists 27 candidates for 15 cases per level, each
classified from the cause in its log or source before any run: 10 existing
cases of `data/` (the `tools-power9` ones), 5 from OBS logs and 12 from
upstream code. Recipe cases may come from upstream sources (GitHub), not only
from OBS. A candidate whose baseline does not fail for its cause gives its
place to a reserve of its level (`expansion.reserves`).

| Level before any run | Candidates |
|---|---|
| N1 | cpufetch, libzita-resampler, minigraph, fermi-lite, ssw, lite-xl-plugin-manager (cases); hatch, dolphin |
| N2 | ksw2, minimap2, asl (cases); sqlite, giada |
| N3 | miniprot (case); wasm-micro-runtime, typst, bazel8, bwa-mem2 |
| N4 | gxhash, brpc, criterion, proot, breakpad, libco, minidump-writer, pwru, uftrace |

In the run `expansion_streamlake_3x20_1` (DeepSeek V4.1 Flash, 3 attempts of
20 rounds) 17 of the 27 passed, by their level before the run: N1 8/8, N2 4/5,
N3 2/5, N4 3/9. The fix that passed moved two of them: hatch to N2 (it skips
the tests of the distributions that hatch has no ppc64le source for, a fact of
ppc64le) and dolphin to N3 (after `ENABLE_GENERIC`, the bundled cpp-ipc knows
no ppc64le). The levels held 13, 16, 16 and 15 cases (suites `n1` to `n4` of
`bench.yaml`) until their check against the reference ports (below).

brpc, pwru and giada failed that run partly for defects of their cases, found
by building them on x86_64 (below). Fixed, they ran again in
`rerun_streamlake_3x20_1`: pwru and giada passed on attempt 3, brpc failed
again without a build. By the level before any run the expansion stands at N1
8/8, N2 5/5, N3 2/5, N4 4/9. dolphin ran again after the fixes of its
environment and test (`dolphin_streamlake_3x20_1`) and passed.

The new candidates are well-known projects (thousands of GitHub stars, or
widely used crates). proot, breakpad and minidump-writer need ptrace in
the build container. Some have an environment of their own: bazel8
(`bazel-power9`, a JDK), dolphin (`dolphin-power9`, its git submodules), giada
(`giada-power9`), pwru (`pwru-power9`, flex and bison) and sqlite
(`sqlite-power9`, Tcl). PrusaSlicer gave its place to sqlite: with its own
dependency superbuild it builds and passes its tests on ppc64le.

Most of the failures left out at the start are of the packaging only: 99 Go
packages fail in `%install`, where their binary crashes in the Go 1.27 runtime
on the OBS ppc64le workers (`fatal error: fault`, SIGSEGV), not in their own
code; rustc dies the same way for five Rust packages.

## Validation on x86_64 (2026-11-23)

A case is valid when its recipe builds on x86_64 as it is and passes its
acceptance test there. A baseline that fails early on ppc64le hides whatever
fails after the architecture's error, so this is checked on an x86_64 host:
`dataset/validate_on_x86.sh WORKDIR CASE...` builds each case in its
environment solved for x86_64 (with `sysroot_linux-64=2.28`, the glibc of the
build container) and runs its acceptance test; `expansion.validation` in the
json has the result.

All 60 cases are valid now. The 20 not yet built on x86_64 in their
environments were built in two rounds (2026-11-23 and 24); twelve needed fixes
that a correct fix on ppc64le would have met as well:

| Case | What was wrong |
|---|---|
| brpc | its own `__STRICT_ANSI__` with `-std=gnu++17`: GCC 16's libstdc++ defines its `__int128` traits twice (12 000 lines of the first baseline); the test's echo example linked protobuf without Abseil |
| pwru | a static link with glibc 2.28, which has `res_search` in libresolv (`netgo` now); `go test` without cgo |
| giada | no libXpm in `giada-power9`, and fmt 12 (giada 1.6.0 needs fmt 10); then, in the rerun on ppc64le, RtMidi and libsamplerate in lib64 and the `std` module CMake 4 builds, which ppc64le's libstdc++ lacks |
| dolphin | cubeb's own submodules, libudev (hardware database, evdev) and the iconv of the bundled SDL; `ctest` outside `Source/UnitTests` |
| minidump-writer | its tests compare GNU build-ids, which the environment's linker does not add |
| gxhash | the test ran `cargo test` outside the crate, without its `.cargo/config.toml` |
| proot | its makefile used the container's binutils 2.30: their objdump cannot read GCC 16's objects, and their strip rewrote the embedded loader's first segment to address 0, which crashes every tracee |
| breakpad | with GCC 16 the stackwalk tools need `fast_source_line_resolver.o`, which their link list lacks |
| uftrace | the pkg-config flags of conda's Python and ncurses carry `--gc-sections`, which dropped the section of its unit tests (now built without both) |
| dealii | plain `ctest` found no tests (deal.II's `test` target sets them up), and its testsuite needs Perl |
| bazel8 | the test built a Java target, which needs rules_java's java_tools, not in `derived/repository_cache` (the test has no network) |
| inspektor-gadget | the test ran `kubectl-gadget version`, which asks a Kubernetes cluster |

dolphin's unit tests pass on x86_64 outside the container; in it, the JIT's
fastmem needs more than Docker's 64 MB of `/dev/shm` (ppc64le has no JIT).
giada's tests crashed with SIGFPE in 2 of 8 runs in the container, each time in
another test; ppc64le raises no SIGFPE on an integer division by zero.

The other 40 cases passed on ppc64le with the model, so their environment and
test accept a fix. Of the failures, a defect changes the result only where the
model reached it: dealii and proot each had a build that compiled and was
rejected by its case's defect (the old test, the corrupted loader), so they
need a new run on ppc64le; for inspektor-gadget, breakpad, uftrace and bazel8
the model made no build, and their results stand.

## Acceptance tests that a wrong fix passes (2026-11-26)

Porting the cases by hand (release v2026.11.26 of
llm-pt-ibm/Build-bench-ppc64le-ports, 59 of the 60) found five acceptance
tests that do not reach the code a fix changes, and one case with no fix in
its package. A passing model shows that a case's environment and test accept a
fix, not that its own fix was right. A weak test changes a result only where
the model passed: it passed four of the five, and two of those passes are
wrong.

| Case | What the test checks | What a fix must change | The model's pass |
|---|---|---|---|
| kluctl | `kluctl version` | the linux-ppc64le data that go-embed-python and go-jinja2 embed (a ppc64le CPython) | wrong (`sample_streamlake_3x20_1`): it embedded the linux-amd64 data, an x86_64 CPython, which ppc64le cannot run to render a template |
| samply | `samply --version` | stack unwinding on powerpc64, which framehop lacks | wrong (`sample_streamlake_3x20_1`): framehop's x86_64 unwinder and register layout on powerpc64 |
| hatch | its test suite, run from the tree the model changed | skip the tests of the distributions it has no ppc64le build of (pypy, 3.7, 3.8) | right (`expansion_streamlake_3x20_1`), but it also deleted the six tests of `TestGetInstalled`, which passed on ppc64le; a suite run from that tree cannot see a deleted test |
| steampipe | `steampipe --version` | `platform.Paths` for linux/ppc64le | right (`sample_streamlake_3x20_1`, attempt 2): the port's paths and home directory fallback |
| python-mitmproxy-wireguard | the module imports | ring 0.17 for boringtun (ring 0.16 has no ppc64le) | none: the model failed |

Three of the tests are stronger since 2026-12-04, each checked on the build
host to pass with the port and to fail with the model's fix, and on x86_64
(`dataset/validate_on_x86.sh`) to pass with the case as it is:

| Case | What the test checks now | The port | The model's fix |
|---|---|---|---|
| kluctl | it renders a small project offline (`kluctl render --offline-kubernetes`): Jinja2 variables, arguments, filters and a loop, through the Python it embeds | passes | fails: `exec format error`, its embedded Python is x86_64 |
| hatch | the suite still has every test of the original sources (`hatch.prepare.sh` fetches the tag's archive; pytest ids compared), then runs as before | passes (2601 of 2601) | fails: the six tests of `TestGetInstalled` are gone |
| python-mitmproxy-wireguard | a WireGuard peer in pure Python (`python-mitmproxy-wireguard_tunnel.py`: X25519, ChaCha20-Poly1305 and the Noise IK handshake, checked against the RFCs' test vectors) sends a UDP datagram and a TCP connection through the package's server on the loopback | passes | none: the model failed |

samply and steampipe have no stronger test here: recording needs perf events,
which the build host (`perf_event_paranoid` 2) and the containers do not give,
and steampipe's query and service need Turbot's PostgreSQL (with its FDW),
which has no ppc64le build. ptcpdump and inspektor-gadget, too, only run their
programs, since capturing and loading BPF programs need root; the model passed
neither. The runs before 2026-12-04 counted the model's passes of kluctl and
hatch, which the new tests fail.

python-PySDL2 has no fix in its package. It is pure Python (ctypes), and its
two tests that fail on ppc64le, `test_SDL_ConvertPixels` and
`TestExtRenderer::test_copy`, fail in the pixel conversion of `py-power9`'s
SDL (conda-forge's SDL2 2.32.56 runs on SDL3 3.4.20): with
`SDL_CPU_FEATURE_MASK=-altivec`, which turns off SDL3's AltiVec code, both
pass (checked on the build host). Its acceptance test runs the tests from the
tree the model changes, so only skipping them, or setting that hint from the
package, passes. The model failed it, so no result changes, but with an SDL3
that converts right its baseline passes, so the case left the sample.

Its place in `expansion`, `n4` and `levels` went to meow_hash, the second N4
reserve, so N4 still holds 15. The first, lurk (a strace in Rust), left the
same day: it tells a system call's entry from its exit by
`PTRACE_GETEVENTMSG`, which the build host's kernel (4.18, AlmaLinux 8) leaves
at 0 at syscall stops (Linux 5.3 and later set it), so no lurk traces a system
call there, whatever its port: a cause outside the architecture, which a
validation on an x86_64 host with a newer kernel does not show.

meow_hash (commit b080caa, `c-power9`) is a single header for x64 and x86 on
AES-NI's `aesdec`. Its baseline fails on `-mavx -maes`; past them come the
header's `#error` for any other architecture and the x86 intrinsics, which GCC
emulates on VSX but for `aesdec`. Its hashes are the same on every platform,
so its acceptance test compares those `meow_example` gives its test buffer and
37 files (0 bytes to 1 MiB) with upstream's x86_64 build; it passes the checks
of `make gen-acceptance` (written by hand, not by the model) and fails against
the unbuilt case. On x86_64 (`dataset/validate_on_x86.sh`) it builds and passes
its test. It left the suites on 2026-12-14 (below).

## Levels against the reference ports (2026-11-26)

The ports of llm-pt-ibm/Build-bench-ppc64le-ports are a fix of every case, each
passing its acceptance test, so the levels were checked against them. A port
may do more than the least valid fix, so a case moved only where the nature of
its fix, and not only its size, disagrees with its level. The lines a port
changes grow with the level, generated or third-party files left out:

| Level | Median lines | Range |
|---|---|---|
| N1 | 4 | 1-16 |
| N2 | 10 | 2-37 |
| N3 | 30 | 4-700 |
| N4 | 77 | 11-908, and generated tables |

Those past their level's range in N1 and N2 are comments or one change made in
several places (libbullet's `__vector`, asl's removed block). Six cases moved:

| Case | From | To | Its fix |
|---|---|---|---|
| kluctl | N3 | N4 | generates the linux-ppc64le data its Python embeds (a ppc64le CPython); N3 came from the model's wrong fix |
| typst | N3 | N4 | moxcms's fixed-point CMYK transform, SSE, AVX and NEON only, in portable Rust, as gxhash's AES rounds |
| wasm-micro-runtime | N3 | N4 | invokeNative in assembly for the ELFv2 ABI and its argument layout; WAMR's generic C invoker passes 32-bit words, its 32-bit targets' layout only |
| rustdesk-server | N4 | N3 | its dependencies only (no crate that needs ring 0.16), 14 lines |
| python-mitmproxy-wireguard | N4 | N3 | boringtun on ring 0.17, a dependency's version, 18 lines |
| bazel8 | N3 | N2 | two one-line changes, `@platforms//cpu:ppc64le` for `:ppc` |

The two that moved down were N4 for a cause outside the package; the criteria
now count a dependency's version to change as N3, and keep in N4 the causes
outside the package that a fix must work around. The levels hold 13, 17, 14
and 16 cases.

## Five cases out: tests that cannot reach the fix (2026-12-04)

samply, steampipe, ptcpdump, inspektor-gadget and pwru left the suites. Their
acceptance tests only run the program (`--version`, `--help`, and pwru's Go
tests), because what their fix changes needs what the build host and its
containers do not give: perf events for samply's recording
(`perf_event_paranoid` 2), Turbot's PostgreSQL for steampipe's queries (no
ppc64le build), and root with BPF for ptcpdump's capture, inspektor-gadget's
gadgets and pwru's tracing. Such a test passes a wrong fix as well as a right
one: the model's pass of samply was wrong, its pass of steampipe right, and it
failed the other three. kluctl, hatch and python-mitmproxy-wireguard, the
other weak tests found above, got stronger tests and stay.

| Case | Level | What the test cannot reach |
|---|---|---|
| samply | N3 | stack unwinding on powerpc64 (recording needs perf events) |
| steampipe | N3 | `platform.Paths` for linux/ppc64le in use (a query needs Turbot's PostgreSQL) |
| ptcpdump | N4 | its BPF objects and registers for ppc64le (capturing needs root and BPF) |
| inspektor-gadget | N4 | its BPF objects and syscall table for ppc64le (loading needs root) |
| pwru | N4 | its vmlinux.h and kprobe registers of PowerPC (tracing needs root and BPF) |

Their data and tests stay in the repository; `dropped` in the json says why
each left. The levels hold 13, 17, 12 and 13 cases (55); the results of the
runs before keep them, so compare a model with others on the same cases.

## meow_hash out: no run has it (2026-12-14)

meow_hash, in the suites since it took python-PySDL2's place on 2026-11-26,
left them. No run has it: the runs of deepseek-v4.1-flash on streamlake/fp8
(3 attempts of 20 rounds), whose results cover the other 54 cases, were all
made from 2026-11-17 to 24, before it came, and that provider no longer serves
the model (on 2026-12-14 none of its 35 endpoints on OpenRouter is
StreamLake's), so it cannot be run as they were. Its data, its acceptance test
and its reference port stay; `dropped` in the json says why it left. The levels
hold 13, 17, 12 and 12 cases (54).

## Ports written again; miniprot to N2 (2026-12-16)

The 43 reference ports that had started from a model's fix in a benchmark run
were written again with Claude Code, from the case and not from that fix, so
that every port is made the same way; each passes its acceptance test. The
levels were checked against them as on 2026-11-26, and one case moved:
miniprot, from N3 to N2. Its port is four lines in one file, a localized
change that needs one fact of ppc64le, as those of ksw2 and minimap2; its N3
came from the fix of run `tools10_1` (4 files). The lines a port changes,
every file of the patch counted:

| Level | Median lines | Range |
|---|---|---|
| N1 | 3 | 1-14 |
| N2 | 4.5 | 1-16 |
| N3 | 11 | 5-31 |
| N4 | 326 | 37-908 |

The levels hold 13, 18, 11 and 12 cases (54). Results of runs made before
this date count miniprot in N3.

## x86_64 checked for every case; seven recipes fixed, libvarlink and cpufetch out (2026-12-17)

`dataset/validate_on_x86.sh` built the 37 cases it had not built on x86_64,
each in its environment solved for x86_64. 27 built and passed their
acceptance tests as they were. In 8 the baseline failed on x86_64 too, for a
defect outside the architecture that the reference port also fixed, so their
failure on ppc64le was not only the architecture's. The recipes of 7 of them
now fix that defect, and their ports keep only the architecture's part:

| Case | Level | What its recipe now does |
|---|---|---|
| lite-xl-plugin-manager | N1 | links with `-pthread` (glibc 2.28 keeps pthread_join in libpthread) |
| bngblaster | N2 | defines `PACKET_IGNORE_OUTGOING` (23), which the kernel headers 4.18 lack |
| xtensor-python | N2 | builds with C++20, which xtensor 0.27 requires |
| librealsense | N2 (N3 until this date) | builds the tools without the examples, which link `OpenGL::GL` without looking for it |
| qcoan | N2 (N3 until this date) | `-include errno.h` (auxtypes.cpp uses `EBUSY`) |
| bwa-mem2 | N3 | `-include stdlib.h -include ctype.h` in safestringlib's `CFLAGS` (GCC 14 and later) |
| libco | N4 | `co_comm.cpp` in the library of `CMakeLists.txt`, as its Makefile has it |

With the new recipes, all seven build and pass their tests on x86_64. On
ppc64le each baseline still fails for the architecture (its `log_failed.txt` is
the new one), and each reduced port passes its acceptance test. libvarlink left
the suites: its test-symbols fails on x86_64 the same way, for the readelf of
binutils 2.30, and its port was only that workaround.

Three more needed a change to be checked on x86_64. The tests of
lite-xl-plugin-manager and cpufetch checked for the ppc64le host (its default
architecture, a POWER CPU), which no x86_64 host passes; they now check for the
build host's architecture, the same as before on ppc64le, where both reference
ports pass them. wl-screenrec failed in bindgen on the `hwcontext_cuda.h` of
ffmpeg 9.1.0, which the x86_64 solve got where the ppc64le lock has 9.0.2:
`dataset/validate_on_x86.sh` now pins each package `env.yaml` names to the
version of the ppc64le lock, and with 9.0.2 it builds and passes. cpufetch
builds on x86_64, but cpufetch 1.07 stops with "malloc failed" on the hybrid
Intel CPU of the only x86_64 host we had, outside the container too (upstream
issue 323). No other release fits: 1.07 is the latest, its later commit fails
the same way, and 1.06 and before lack the PowerPC defect of the case. So
cpufetch left the suites too.

So all 52 cases build and pass their tests on x86_64. The lines a port
changes, with the reduced ports:

| Level | Median lines | Range |
|---|---|---|
| N1 | 3 | 2-14 |
| N2 | 4 | 1-16 |
| N3 | 11 | 2-31 |
| N4 | 326 | 36-908 |

The levels hold 12, 18, 10 and 12 cases (52). Runs made before this date built
the seven cases with their earlier recipes, and include libvarlink and cpufetch.

## librealsense and qcoan to N2 (2026-12-17)

With the recipes fixed, the reduced ports of two N3 cases are the size of an
N2 fix, and the levels were checked against them again. librealsense's port is
one line in one file: the PowerPC branch of `CMake/unix_config.cmake` matches
`powerpc64(le)?-linux-gnu`, which the conda triplet
(`powerpc64le-conda-linux-gnu`) does not, so the build gets the x86 branch and
`-mssse3`. The error does not point there (every CMake header check fails), so
it is not N1. qcoan's port is four lines in two makefiles: ppc64le in its
architecture detection, the `unknown arch` of the error, and `-fsigned-char`,
since the code relies on a signed `char`, the fact of ppc64le that N2 names.
Both move from N3 to N2. The lines a port changes:

| Level | Median lines | Range |
|---|---|---|
| N1 | 3 | 2-14 |
| N2 | 4 | 1-16 |
| N3 | 15.5 | 6-31 |
| N4 | 326 | 36-908 |

The levels hold 12, 20, 8 and 12 cases (52). Results of runs made before this
date count librealsense and qcoan in N3.

## Three N3 cases: ncbi-vdb, rye and SPTAG (2026-12-18)

To compare models level by level, each level should hold about 15 cases; N3
held 8. A search for N3 candidates (the failing builds of openSUSE Factory and
of its development projects, Debian's ppc64el build failures, GitHub's code
search for architecture errors) found three causes the suite lacked, now
cases. The others it found repeat a cause the suite has (sra-tools, of
ncbi-vdb's tables; an app with JUCE bundled, as noise-suppression-for-voice) or
are of another level. Seven of those are reserves, case directories with their
baselines: libultrahdr and bvh (N1), megahit and drawterm (N2), vlang,
reprozip and cen64 (N4).

| Case | Environment | Failure on ppc64le | Reference port | Acceptance test |
|---|---|---|---|---|
| ncbi-vdb 3.4.1 | `c-power9` | `unknown architecture ppc64le` in `build/env.cmake` | ppc64le in that architecture table (64-bit, with a 128-bit integer) and a directory of compiler headers for it, those of arm64 (GCC builtins, no assembly): 23 lines, 7 files | its CTest suite as released (194 tests, their sources checked) but for the 42 that need the network: 152 tests |
| rye 0.44.0 | `rust-power9` | `cpufeatures`'s `compile_error!` (aarch64, loongarch64 and x86 only) | the vendored monotrail-utils takes `cpufeatures` only on x86, where its code uses it (its manifest and checksum): 4 lines, 2 files | rye registers the environment's Python, creates, pins and shows a project and bumps its version, offline; its unit tests (24) |
| SPTAG (main `cafdd0a`) | `c-power9` | `-mavx2` and `-mavx` for its distance functions | the SSE and AVX functions, their flags and `cpuid` on x86 only; elsewhere the portable functions the project has for CPUs without SSE: 47 lines, 7 files | SPTAGTest: distances against plain loops, KDT, BKT and SPANN indexes, concurrent, filtered and multi-index search, a rebuilt index's recall (32 test cases) |

Each case's baseline fails on ppc64le for the architecture, its reference port
passes its acceptance test there, and the test fails against the unbuilt case.
On x86_64 (`dataset/validate_on_x86.sh`) each builds as it is and passes its
test. Two needed more than the cause their baseline showed:

- SPTAG's socket server, client and aggregator, and the wrappers of the client,
  use Boost.Asio's `io_service`, which Boost removed in 1.87 (the environment
  has 1.92): they fail on any architecture, hidden on ppc64le by the earlier
  `-mavx2`. The recipe builds the library, its index builder and searcher and
  SPTAGTest.
- ncbi-vdb's first build on x86_64 failed in CMake: the script's x86_64
  environment, set up on 2026-11-23 before the script pinned the versions of
  the ppc64le lock, had CMake 4.5.1, and ncbi-vdb's `install(SCRIPT CODE ...)`
  is an error from CMake 4.5. With the lock's 4.4.5 there it builds and passes.

The tests were written by hand, with the checks of `make gen-acceptance`
(`bash -n`, its conventions and static rules, and a run against the unbuilt
case) but without its model. ncbi-vdb's leaves out the tests that read SRA,
WGS and RefSeq data from NCBI's servers or ask its resolver service, those
that connect to other hosts (KNS, cloud, mbedtls) and one that installs a
package from PyPI; it runs eight tests that share files with another after
the others, one at a time (two of them, VDB-3060 and VDB-3061, both clear
`$HOME/test_root_history`, and once failed a port's build when they ran
together). rye has no ppc64le build of Python or uv in its download
lists, so on ppc64le it fetches no toolchain, network or not, and its test
checks what it does offline. Its fix lies in a vendored crate's manifest, which
no run on ppc64le executes: its test checks that rye works, as those of the
other cases whose fix is a dependency (awww, rustdesk-server).

The ports put the three in N3 by their nature: ppc64le added to a
per-architecture table with its headers (ncbi-vdb), a vendored crate (rye), SIMD
code in several files (SPTAG). rye's port is the smallest of N3, 4 lines, as
awww's same fix of `cpufeatures`, but it is in a vendored crate, which N3
names. With them the lines a port changes in N3 have a median of 17 (4-47).
The levels hold 12, 20, 11 and 12 cases (55). DeepSeek V4.1 Flash on
DeepInfra, with the budget of the other runs, repaired all three
(`n3new_deepinfra_3x20_1`, at 474c39e): rye in its first attempt, SPTAG in its
second and ncbi-vdb in its third. Its fix of ncbi-vdb is the port's, in three
spots of `build/env.cmake` (the table, the bits, arm64's headers as
ppc64le's); of rye, a fallback in the vendored `cpufeatures` itself; of
SPTAG, a compatibility header and the dispatch in five files.

## Simple: a few lines (a compiler flag, a macro, a list of architectures)

| Package | Status | Why it fails on ppc64le |
|---|---|---|
| cpufetch | out (2026-12-17) | an undeclared variable in the PowerPC code (`src/ppc/udev.c`) |
| asl | case | `-march=athlon64` in the x86_64 `Makefile.def`, then 64-bit types defined twice for PowerPC 64 |
| libzita-resampler | case | `-march=native` and `-DENABLE_SSE2` |
| lite-xl-plugin-manager | case | no `LPM_ARCH_PROCESSOR` for ppc64le |
| ksw2 | case | `-march=native`, and SSE kernels that are empty without SSE2 |
| fermi-lite | case | SSE2 intrinsics without a guard |
| ssw | case | SSE2 intrinsics without a guard |
| minimap2 | case | `-msse2`, `-msse4.1`, `-mno-sse4.1` |
| minigraph | case | `-msse4` (the sources use no intrinsics) |
| miniprot | case | `__m128i` with neither SSE nor NEON |
| rtlsdr-airband | C | CMake's `PLATFORM=native` gives `-march=native` |
| trigger-rally | C | `-march=native` (a game: SDL, OpenAL) |
| ttynvt | C | `struct termios2` does not exist on PowerPC (needs fuse) |
| syncterm | C | `#error "Need to describe target architecture"` (SDL2, X11) |
| steampipe | C | Go: `platform.Paths` defined only for amd64 and arm64 (build tags) |
| awww | C | Rust: an old `cpufeatures` crate refuses ppc64 |
| megahit | reserve | `-mbmi2` and `-mpopcnt`, then x86 `cpuid` assembly and BMI2's `_pdep` (N2) |
| libultrahdr | reserve | its CMake's architecture detection stops at ppc64le |
| bvh | reserve | `-march=native` for its tests |
| drawterm | reserve | no `posix-ppc64le` port directory (`Make.pthread`'s `posix-port` fits; N2) |
| metabat | P | Debian: not built on ppc64el |
| mecat2 | P | Debian: not built on ppc64el |
| soapdenovo2 | P | Debian: not built on ppc64el |
| pftools | P | Debian: not built on ppc64el |

## Medium: porting a piece of architecture-specific code

Build failures:

| Package | Status | Why it fails on ppc64le |
|---|---|---|
| clanlib | C | x86 inline assembly (`cpuid`, `pushl`) in its core |
| python-mitmproxy-wireguard | C | Rust: `ring` 0.16 has no ppc64le (0.17 has), so `Cargo.lock` needs updating |
| rustdesk-server | C | Rust: `ring` 0.16, as above |
| spotifyd | C | Rust: `aws-lc-sys` does not compile for ppc64le |
| inspektor-gadget | C | Go/eBPF: the generated eBPF code exists for amd64 and arm64 only |
| ptcpdump | C | Go/eBPF: as above |
| python-nanobind | C | Eigen's AltiVec code path does not compile |
| dealii | C | the VSX vectorization path does not compile |
| noise-suppression-for-voice | C | JUCE does not know ppc64le |
| giada | C | JUCE, as above |
| boxfort (and criterion) | P | trampolines in assembly for x86 and ARM only |
| massivethreads | P | context switching in assembly for x86 and ARM only |
| reprozip | reserve | registers and system call tables for x86 only (N4) |
| ncbi-vdb | case | no ppc64le in its architecture table and compiler headers |
| rye | case | Rust: the vendored monotrail-utils takes `cpufeatures` on every architecture |
| proot | P | Debian: not built on ppc64el |
| libx86 | P | Debian: not built on ppc64el |
| Vc | P | SIMD library for x86 and ARM |
| SPTAG | case | AVX code; cpuid to choose it |
| cen64 | reserve | SSE intrinsics throughout, an RSP directory per architecture (N4) |
| vlang | reserve | its generated bootstrap C and vlib lack ppc64le's `struct stat` and `gettid` (N4) |

Probable, x86 intrinsics without a fallback (Debian patches them to use
SIMDe): bowtie2, hisat2, kalign, spoa, abpoa, plink1.9, plink2, salmon, rapmap,
wtdbg2, last-align, fasta3, gmap, parasail, macs, metaeuk, mmseqs2, scrappie,
snap-aligner, hhsuite, examl, iqtree, iqtree3, cmaple, libgssw, libdozeu,
consensuscore, pbcopper, rna-star, plast, seqan-raptor, python-skbio, kitty,
wabt, z3, openmm, onednn. Most build with make or CMake and zlib, so
`envs/tools-power9` fits many of them.

Test failures (the acceptance test runs the project's tests):

| Package | Status | What fails on ppc64le |
|---|---|---|
| backward-cpp | C | division by zero raises no SIGFPE on PowerPC |
| json-schema-validator | C | an e-mail check with UTF-8 (probably `char` being unsigned on PowerPC) |
| geos | C | 1 of 535 tests (probably fused multiply-add rounding) |
| python-emcee | C | no `float128`: `long double` differs on ppc64le |
| lpcnet | C | the `SIMD_functions` test |
| sqlite3 | C | `waliter.test` (possibly the 64 KB pages) |
| blosc2 | C | 1 of 7 tests |
| ensmallen | C | `lrsdp_test` |
| libcdada | C | `str_test` aborts |

## Hard: very large builds, JIT or code generation, or a deep cause

| Package | Status | Why |
|---|---|---|
| tensorflow | case | Bazel; see the case |
| jaxlib | case | Bazel; see the case |
| python-torch | case | RPM case |
| samply | C | Rust: `framehop` has no unwinder for ppc64 |
| ffcall | C | its calling-convention assembly fails the `vacall` tests |
| godot3 | C | SSE in the bundled libvpx |
| mame, mariadb | C | test failures in very large projects |
| vectorscan, llvm23, nodejs26, nodejs-electron, openvino, ollama, bazel8 | C | fail on ppc64le, but the end of the log does not show why: investigate first |
| hyperscan | P | x86 only (vectorscan is its portable fork) |
| LuaJIT | P | no PowerPC 64 port upstream |
| iisignature, libxsmm | P | x86 JIT |
| wasmedge, dart-sdk, ldc, ghdl (mcode), ispc, tcc, chibicc | P | compilers or runtimes with no ppc64le code generation |
| uftrace, dtrace, seastar | P | low-level, architecture-specific runtime code |

## Not suitable

- Tools that only make sense on x86: cpuid, msr-tools, dmidecode, x86info,
  memtest86+, fasm, the `intel-*` packages.
- Emulators built around an x86 JIT: pcsx2, yuzu; firmware and boot loaders.
- 79 openSUSE packages, nearly all in Go, that fail only in RPM packaging
  (`%install`, rpmlint): their own build does not fail.

## Adding a candidate

```bash
make new-case CASE=<name> SOURCE=<url of a release archive> ENV=tools-power9
make baseline CASE=<name>      # must fail, for the reason above
make gen-acceptance CASE=<name>  # a strong model writes the acceptance test
make prepare-test CASE=<name>    # if its test has a prepare script (gen-acceptance runs it)
make check-case CASE=<name>
dataset/validate_on_x86.sh <workdir> <name>   # on an x86_64 host
```

Then write `build.sh` as the project builds on x86_64 and an acceptance test
that checks what it built against an x86_64 build (see the ten cases above;
`make gen-acceptance` writes one and checks what can be checked on the target),
check on an x86_64 host that the case builds and passes its test there, and
move the package's line here to "case".
