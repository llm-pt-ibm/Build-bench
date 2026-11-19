#!/bin/bash
# Acceptance test of bwa-mem2: it indexes a reference of 30 kb and maps 300
# reads of 120 bases (some reverse-complemented, with substitutions) to it, and
# the alignments are those of an x86_64 build (positions, strands, CIGARs,
# mapping qualities and edit distances). The data come from a fixed
# pseudo-random generator. It runs without network on what build.sh left in
# $BENCH_SRC_DIR ($BENCH_CACHE_DIR: scratch space) and passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/bwa-mem2
[ -x "$src/bwa-mem2" ] || { echo "error: the build left no bwa-mem2"; exit 1; }
work=$BENCH_CACHE_DIR/bwa-mem2-acceptance
rm -rf "$work"; mkdir -p "$work"; cd "$work"

# Park-Miller generator: exact in awk's doubles, the same on every machine
awk 'function r() { s = (s * 16807) % 2147483647; return s }
BEGIN {
  s = 20261118; split("A C G T", b, " ")
  ref = ""; for (i = 0; i < 30000; i++) ref = ref b[r() % 4 + 1]
  print ">chr1" > "ref.fa"
  for (i = 1; i <= 30000; i += 60) print substr(ref, i, 60) > "ref.fa"
  comp["A"] = "T"; comp["C"] = "G"; comp["G"] = "C"; comp["T"] = "A"
  for (n = 1; n <= 300; n++) {
    pos = r() % (30000 - 120) + 1; read = substr(ref, pos, 120)
    for (k = r() % 4; k > 0; k--) { p = r() % 120 + 1; read = substr(read, 1, p - 1) b[r() % 4 + 1] substr(read, p + 1) }
    if (r() % 2) { rc = ""; for (i = 120; i >= 1; i--) rc = rc comp[substr(read, i, 1)]; read = rc }
    q = ""; for (i = 0; i < 120; i++) q = q "I"
    printf "@read%d\n%s\n+\n%s\n", n, read, q > "reads.fq"
  }
}'
"$src/bwa-mem2" index ref.fa > index.log 2>&1 || { tail index.log; echo "error: bwa-mem2 index failed"; exit 1; }
"$src/bwa-mem2" mem -t 1 ref.fa reads.fq > out.sam 2> mem.log || { tail mem.log; echo "error: bwa-mem2 mem failed"; exit 1; }
# name, flag, reference, position, mapping quality, CIGAR and the NM tag
grep -v '^@' out.sam | awk -F'\t' '{ nm = ""; for (i = 12; i <= NF; i++) if ($i ~ /^NM:i:/) nm = $i
                                     print $1, $2, $3, $4, $5, $6, nm }' > alignments.txt
echo "$(wc -l < alignments.txt) alignments, $(awk '$2 != 4' alignments.txt | wc -l) mapped"
sum=$(md5sum < alignments.txt | cut -d' ' -f1)
[ "$sum" = 9e10adb1a2086e12d9f31fd99fee8687 ] || { echo "FAIL: the alignments differ from an x86_64 build's ($sum)"; head -5 alignments.txt; exit 1; }
echo "PASS bwa-mem2"
