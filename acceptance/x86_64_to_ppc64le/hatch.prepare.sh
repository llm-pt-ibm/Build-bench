#!/bin/bash
# Test assets of hatch: the sources of hatch 1.18.0 as the case got them (its
# tag's archive), whose tests the acceptance test compares with those of the
# tree it runs: a fix may skip a test, not delete it.
set -euo pipefail
url=https://github.com/pypa/hatch/archive/refs/tags/hatch-v1.18.0.tar.gz
sha256=6345f438899955251bc7d9669960b6c5d9a0d4cbf61c0612111d67423d56daa9
out=$BENCH_TEST_ASSETS/hatch-v1.18.0.tar.gz
"${PYTHON:-python3}" -c 'import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], sys.argv[2])' "$url" "$out"
echo "$sha256  $out" | sha256sum -c -
