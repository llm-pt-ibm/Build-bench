#!/bin/bash
# Acceptance test of meow_hash: the meow_example that build.sh built hashes its
# test buffer and 37 files the test writes (pseudo-random bytes, 0 bytes to
# 1 MiB, the sizes around each boundary of the hash's 16-, 32- and 256-byte
# blocks), and each hash must be the one upstream's build on x86_64 (AES-NI)
# gives; the utilities upstream builds with it (meow_test, meow_search,
# meow_bench) must be built too. It runs without network on what build.sh left
# in $BENCH_SRC_DIR ($BENCH_CACHE_DIR: scratch space) and passes with exit
# status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/meow_hash
for b in meow_example meow_test meow_search meow_bench; do
  [ -x "$src/build/$b" ] || { echo "error: the build left no build/$b"; exit 1; }
done
work=$BENCH_CACHE_DIR/meow-acceptance
rm -rf "$work"
mkdir -p "$work/in"

cat > "$work/gen.c" <<'GEN'
/* the inputs: in-<size> for each size, xorshift64 bytes seeded by the size */
#include <stdio.h>
#include <stdlib.h>
int main(int argc, char **argv)
{
    for (int a = 2; a < argc; a++) {
        long n = atol(argv[a]);
        char path[4096];
        snprintf(path, sizeof path, "%s/in-%ld", argv[1], n);
        FILE *f = fopen(path, "wb");
        if (!f)
            return 1;
        unsigned long long x = 0x9E3779B97F4A7C15ull ^ (unsigned long long)n;
        for (long i = 0; i < n; i++) {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            fputc((int)(x >> 56), f);
        }
        if (fclose(f))
            return 1;
    }
    return 0;
}
GEN
"${CC:-gcc}" -O1 -o "$work/gen" "$work/gen.c"

# size, and the Meow hash (0.5/calico, default seed) of in-<size> on x86_64
expected='
  0 75A7B555-0383265E-657CA02A-5859C045
  1 6C0C3517-245A77EA-D7B3C5B6-99F95D67
  2 1A2477F9-3F8C67D4-D90C14AE-52D31010
  3 A5C3F094-2A4F4E32-34CB852A-8CA9528D
  7 303EDD6F-24950290-78061A07-228C2B87
  8 1406F60F-6EF0F559-420DFA92-750AB992
  15 37878732-E32F3364-CC569DF6-3A8EFB42
  16 C06F7F9D-4921698F-953A9CEE-A113A72A
  17 78CFCC4D-EC6E54A7-1960E835-E232B800
  31 7A0D3164-FC5F522F-6C3428E5-590084D0
  32 A26F3303-048D7131-EC2A2AD0-3C484191
  33 1FFB12F4-68F8B0FB-BE4C09E1-3EBFE5C9
  63 7E21A719-25719403-6F5AB7DD-588C0899
  64 2BE1CBDC-0B1D5231-56D0A3DE-2C1D02E1
  65 D7BB67C2-DCC6620D-C273EDFE-1B3F4576
  127 24798BDC-21CDD190-AAFCC852-EBC9D249
  128 8C3E2486-73A4C7D2-BA2D056D-DC93395A
  129 7D41B4FB-0097DAD8-E9D33FF1-CF44C6AE
  255 F7500267-3F2B83D7-CD09DF00-D0F443D8
  256 EEC4B1E4-3249B35B-F8D2DD8B-2251B026
  257 22E91AEE-AF938E46-EC200E6A-4BB1202A
  300 DA6BEFC3-D6350BBD-9AADB91E-A906827E
  511 12998114-F2959D73-A58850DD-553D52BC
  512 DD41322C-8A057BFA-9C071953-74212CAB
  513 73CCD6D7-03655797-100A636A-B363720C
  1000 2F91B22F-061654C6-0D140DFC-B26FD729
  1023 8D32887E-710E269C-6F9F4404-46491286
  1024 81841F66-58EAF90F-FFC3B657-048DDA64
  1025 39779B16-E01E2446-693F860E-C06477CB
  4095 5AED3D36-C0E0A2FF-EEEE545D-48E0339B
  4096 50FD02B1-69B37BF7-215B0F9D-FCF71BD5
  4097 D10F6B97-85698C9F-A0255D27-9F36DA13
  65535 EE04980F-054F0A8A-6DAB5BD9-F7557CAA
  65536 E04860C2-2BFE98D0-2AE67219-07DF988D
  65537 9BCBFFC3-E6220FAC-34E09743-F34E650E
  100003 DE36CDDF-7626A917-80A43E0F-6D0B9870
  1048583 575500FA-0641EE28-6A0B7D4E-557162B2
'
"$work/gen" "$work/in" $(awk '{print $1}' <<< "$expected")

hash_of() {   # the hash meow_example prints (its second line for a file)
  "$src/build/meow_example" "$@" | sed -n 's/^    \([0-9A-F]\{8\}\(-[0-9A-F]\{8\}\)\{3\}\)$/\1/p'
}
failed=0
while read -r size want; do
  [ -n "$size" ] || continue
  got=$(hash_of "$work/in/in-$size")
  if [ "$got" = "$want" ]; then
    echo "ok    $size bytes: $got"
  else
    echo "FAIL  $size bytes: ${got:-no hash}, expected $want"
    failed=$((failed + 1))
  fi
done <<< "$expected"
want=1DCA5238-AEED2266-C77C0C4C-8300076B
got=$(hash_of)
if [ "$got" = "$want" ]; then
  echo "ok    its test buffer: $got"
else
  echo "FAIL  its test buffer: ${got:-no hash}, expected $want"
  failed=$((failed + 1))
fi
[ "$failed" = 0 ] || { echo "$failed hashes differ from upstream's (AES-NI)"; exit 1; }
echo "PASS meow_hash"
