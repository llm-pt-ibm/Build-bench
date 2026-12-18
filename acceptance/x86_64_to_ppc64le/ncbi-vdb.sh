#!/bin/bash
# Acceptance test of ncbi-vdb: the project's test suite (CTest, in the build
# tree), with its tests as released (ncbi-vdb 3.4.1: their sources and CMake
# files unchanged, all 194 of them), passes, but for the 42 that need the
# network, which the test has not: they read SRA, WGS and RefSeq data from
# NCBI's servers or ask its resolver service, connect to other hosts (the
# KNS, cloud and mbedtls tests) or install a Python package from PyPI
# (Test_CIPHER). Eight tests that share files with another (the cache-tee,
# krypto and stdin observer tests, and VDB-3060 and VDB-3061, which both clear
# $HOME/test_root_history) run after the others, one at a time. It runs
# without network on what build.sh left in $BENCH_SRC_DIR ($BENCH_CACHE_DIR:
# scratch space) and passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/ncbi-vdb
build=$src/_build
for lib in libncbi-vdb.so libncbi-wvdb.so; do
  [ -f "$build/lib/$lib" ] || { echo "error: the build left no _build/lib/$lib"; exit 1; }
done
[ -f "$build/CTestTestfile.cmake" ] || { echo "error: the build left no tests in _build"; exit 1; }

# the tests decide, not edits of them
sum=$(cd "$src" && find test -type f \( -name '*.c' -o -name '*.cpp' -o -name '*.h' -o -name '*.hpp' \
        -o -name CMakeLists.txt -o -name '*.cmake' \) -print0 | LC_ALL=C sort -z | xargs -0 md5sum \
      | md5sum | cut -d' ' -f1)
[ "$sum" = 30b69a04ff046e5bb93665be5870bd9c ] || { echo "error: the test sources were changed"; exit 1; }
total=$(ctest --test-dir "$build" -N --no-tests=error | sed -n 's/^Total Tests: //p')
[ "$total" = 194 ] || { echo "error: the build has ${total:-no} tests, not the suite's 194"; exit 1; }

network=(Test_EXT_mbedtls SlowTest_KFS_cachetee3 Test_CLOUD_gcp Test_CIPHER
  Test_KDB_KRManager Test_KDB_KWManager Test_KDB_Kdb Test_KDB_Wkdb Test_KDB_rblob Test_KDB_wblob
  SlowTest_VDB_vdb SlowTest_VDB_dependencies_dflt Test_VDB_dependencies_404first
  Test_VDB_dependencies_wgs Test_VDBManagerGetObjVersion Test_VDB_view_cursor Test_VDB_link
  SlowTest_VDB_tablecursor SlowTest_VDB_vdb-slow Test_Axf_RestoreRead
  Test_VFS_resolver-with-log Test_VFS_services Test_VFS_cache_sdl Test_VFS_caching
  Test_VFS_no-nm-cgi Test_VFS_vfs_resolve Test_VFS_file_observer Test_VFS_resolver_dflt
  Test_VFS_VPATH_open-read-read Test_VFS_VPATH_open-read-update Test_VFS_VPATH_open-update-read
  Test_VFS_VPATH_open-update-update Test_Align_Config_Tool Test_Align_Config Test_Align_Config_2
  Test_Align_Config_3 Test_KNS_dflt SlowTest_KNS_http Test_KNS_http_request Test_KNS_connect
  Test_KNS_timeouts Test_KNS_aws-proxy)
serial=(Test_KFS_cachetee Test_KFS_cachetee2 Test_KRYPTO_encdec Test_KRYPTO_reenc
  Test_KNS_stdin-observer-empty Test_KNS_stdin-observer-not_empty Test_VDB_VDB-3060 Test_VDB_VDB-3061)
alternatives() { local IFS='|'; echo "^($*)\$"; }

export HOME=$BENCH_CACHE_DIR/home   # the tests' user configuration
rm -rf "$HOME"; mkdir -p "$HOME"
ctest --test-dir "$build" --output-on-failure --no-tests=error -j "$BENCH_JOBS" --timeout 900 \
  -E "$(alternatives "${network[@]}" "${serial[@]}")"
ctest --test-dir "$build" --output-on-failure --no-tests=error -j 1 --timeout 900 \
  -R "$(alternatives "${serial[@]}")"
echo "PASS ncbi-vdb"
