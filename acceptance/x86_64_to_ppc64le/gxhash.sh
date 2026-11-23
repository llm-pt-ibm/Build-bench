#!/bin/bash
# Acceptance test of gxhash: the crate's own tests pass, and a program built
# against it gives the hashes that gxhash 3.x documents as stable across
# platforms (those of its is_stable test, as on x86_64 and aarch64). It runs
# without network on what build.sh left in $BENCH_SRC_DIR ($BENCH_CACHE_DIR:
# scratch space) and passes with exit status 0.
set -euo pipefail
src=$BENCH_SRC_DIR/gxhash
export CARGO_HOME=$BENCH_CACHE_DIR/cargo
# from the crate's directory, where cargo reads its .cargo/config.toml
# (target-cpu=native, which its x86 and ARM code require)
(cd "$src" && cargo test --release --offline --jobs "$BENCH_JOBS")

work=$BENCH_CACHE_DIR/gxhash-stable
rm -rf "$work"; mkdir -p "$work/src"
cat > "$work/Cargo.toml" <<TOML
[package]
name = "gxhash-stable"
version = "0.1.0"
edition = "2021"

[dependencies]
gxhash = { path = "$src", default-features = false }
TOML
cat > "$work/src/main.rs" <<'RS'
use gxhash::gxhash32;

fn main() {
    let cases: [(&[u8], i64, u32); 7] = [
        (&[0u8; 0], 0, 2533353535),
        (&[0u8; 1], 0, 4243413987),
        (&[0u8; 1000], 0, 2401749549),
        (&[42u8; 4242], 42, 4156851105),
        (&[42u8; 4242], -42, 1981427771),
        (b"Hello World", i64::MAX, 1156095992),
        (b"Hello World", i64::MIN, 540827083),
    ];
    let mut bad = 0;
    for (input, seed, want) in cases {
        let got = gxhash32(input, seed);
        if got != want {
            println!("gxhash32(len {}, seed {}) = {} (stable value {})", input.len(), seed, got, want);
            bad += 1;
        }
    }
    if bad > 0 { std::process::exit(1); }
    println!("stable hashes: ok");
}
RS
RUSTFLAGS="-C target-cpu=native" cargo run --release --offline --quiet --manifest-path "$work/Cargo.toml" \
  --target-dir "$BENCH_CACHE_DIR/gxhash-stable-target"
echo "PASS gxhash"
