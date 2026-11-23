#!/bin/bash
# Build recipe for Dolphin 2609b, as it builds on x86_64 without its Qt GUI
# (CMake): the NoGUI frontend, dolphin-tool and the unit tests, with the bundled
# libraries of Externals/. Those are git submodules, which the environment
# envs/dolphin-power9 checked out at the tag's commits ($DOLPHIN_SRC); they are
# copied in as a recursive clone has them. It runs from the case directory,
# with $BENCH_CACHE_DIR (this run's build state), $BENCH_SHARED_CACHE_DIR
# (caches kept across runs) and $BENCH_JOBS.
set -euo pipefail
cd dolphin
for p in $(awk '$1 == "path" { print $3 }' .gitmodules); do
  if [ -z "$(ls -A "$p" 2>/dev/null)" ] && [ -d "$DOLPHIN_SRC/$p" ]; then
    mkdir -p "$p"; cp -a "$DOLPHIN_SRC/$p/." "$p/"; rm -f "$p/.git"
  fi
done
# The environment has no libudev, which the hardware database and the evdev
# controller backend need, and its libiconv is not one the bundled SDL can
# export, so those are off (on any architecture).
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DUSE_SYSTEM_LIBS=OFF \
  -DENABLE_QT=OFF -DENABLE_NOGUI=ON -DENABLE_X11=OFF -DENABLE_EGL=OFF \
  -DENABLE_ALSA=OFF -DENABLE_PULSEAUDIO=OFF -DENABLE_LLVM=OFF -DENCODE_FRAMEDUMPS=OFF \
  -DENABLE_HWDB=OFF -DENABLE_EVDEV=OFF -DSDL_SYSTEM_ICONV=OFF \
  -DUSE_DISCORD_PRESENCE=OFF -DENABLE_AUTOUPDATE=OFF -DENABLE_ANALYTICS=OFF -DENABLE_TESTS=ON
cmake --build build --parallel "$BENCH_JOBS"
cmake --build build --parallel "$BENCH_JOBS" --target tests
