#!/bin/bash
# Build recipe for SPTAG (Microsoft's library and tools for approximate nearest
# neighbor search over large vector sets), as it builds on x86_64: CMake with
# its git submodule ThirdParty/zstd (../zstd), without TBB, which the
# environment lacks (RocksDB, SPDK and GPU are off by default). It builds the
# library, its index builder and searcher and its test program (SPTAGTest),
# not the socket server, client and aggregator, nor the wrappers of the client:
# they use Boost.Asio's io_service, which Boost removed in 1.87 (the
# environment has 1.92), so they fail on any architecture. It runs from the
# case directory in the environment envs/c-power9, with $BENCH_CACHE_DIR (this
# run's build state), $BENCH_SHARED_CACHE_DIR (caches kept across runs) and
# $BENCH_JOBS.
set -euo pipefail
cd SPTAG
[ -f ThirdParty/zstd/build/cmake/CMakeLists.txt ] || { rmdir ThirdParty/zstd 2>/dev/null || true; ln -sfn ../../zstd ThirdParty/zstd; }
cmake -S . -B _build -DCMAKE_BUILD_TYPE=Release -DTBB=OFF -DCMAKE_POLICY_VERSION_MINIMUM=3.5
cmake --build _build --parallel "$BENCH_JOBS" --target SPTAGLib indexbuilder indexsearcher SPTAGTest
