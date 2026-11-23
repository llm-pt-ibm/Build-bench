#!/bin/bash
# Acceptance test of brpc: the echo example (example/echo_c++) is built against
# the built libbrpc, its server runs on the loopback and its client gets
# responses for some seconds; bthreads run both. It runs without network on
# what build.sh left in $BENCH_SRC_DIR ($BENCH_CACHE_DIR: scratch space) and
# passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/brpc
deps=$BENCH_SRC_DIR/deps
[ -f "$src/build/output/lib/libbrpc.a" ] || { echo "error: the build left no build/output/lib/libbrpc.a"; exit 1; }
[ -f "$src/build/output/include/brpc/server.h" ] || { echo "error: the build left no brpc headers"; exit 1; }

work=$BENCH_CACHE_DIR/brpc-echo
rm -rf "$work"
# the example links libprotobuf alone, and the environment's protobuf needs
# Abseil, whose libraries libbrpc.a uses through protobuf's headers: they go at
# the end of the link line, as protobuf.pc lists them
cmake -S "$src/example/echo_c++" -B "$work" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_CXX_STANDARD_LIBRARIES="$(pkg-config --libs protobuf)" \
  -DCMAKE_PREFIX_PATH="$deps${CMAKE_PREFIX_PATH:+;$CMAKE_PREFIX_PATH}"
cmake --build "$work" --parallel "$BENCH_JOBS"

port=$((20000 + RANDOM % 20000))
cd "$work"
./echo_server -port="$port" > server.log 2>&1 &
server=$!
trap 'kill $server 2>/dev/null || true' EXIT
for _ in $(seq 50); do grep -q "is serving on" server.log 2>/dev/null && break; sleep 0.2; done
timeout 20 ./echo_client -server="127.0.0.1:$port" -interval_ms=100 > client.log 2>&1 || true
responses=$(grep -c "Received response" client.log || true)
echo "echo_client got $responses responses"
if [ "$responses" -lt 20 ]; then
  echo "--- client"; tail -20 client.log; echo "--- server"; tail -20 server.log
  exit 1
fi
echo "PASS brpc"
