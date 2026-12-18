#!/bin/bash
# Acceptance test of SPTAG: the project's own tests (SPTAGTest, Boost.Test) of
# its distance functions, each compared with a plain loop on int8, int16 and
# float vectors (DistanceTest, SIMDTest), and of the indexes that use them: KDT,
# BKT and SPANN indexes built, saved, loaded, searched, added to and deleted
# from on vectors with known nearest neighbors (AlgoTest), searches and
# updates from several threads (ConcurrentTest), filtered and multi-index
# searches (FilterTest, MultiIndexScanTest), the recall of a rebuilt index
# against the first (ReconstructIndexSimilarityTest), and the tests of its
# helpers. Left out: the performance, experiment and SSD serving suites (long,
# or data sets the case lacks), and IterativeScanTest and SPFreshTest, about
# five minutes each, over the same distances and indexes. It runs without
# network on what build.sh left in $BENCH_SRC_DIR ($BENCH_CACHE_DIR: scratch
# space) and passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/SPTAG
for f in SPTAGTest indexbuilder indexsearcher; do
  [ -x "$src/Release/$f" ] || { echo "error: the build left no Release/$f"; exit 1; }
done
[ -f "$src/Release/libSPTAGLib.so" ] || { echo "error: the build left no Release/libSPTAGLib.so"; exit 1; }
# the tests write their indexes in the current directory
work=$BENCH_CACHE_DIR/sptag-acceptance
rm -rf "$work"; mkdir -p "$work"; cd "$work"
"$src/Release/SPTAGTest" --report_level=short \
  --run_test=DistanceTest/TestDistanceComputation --run_test=SIMDTest --run_test=AlgoTest \
  --run_test=ConcurrentTest --run_test=FilterTest --run_test=MultiIndexScanTest \
  --run_test=ReconstructIndexSimilarityTest --run_test=Base64Test --run_test=CommonHelperTest \
  --run_test=StringConvertTest --run_test=IniReaderTest
echo "PASS SPTAG"
