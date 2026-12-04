#!/bin/bash
# Acceptance test of python-mitmproxy-wireguard: the wheel installs, and its
# WireGuard server carries a UDP datagram and a TCP connection on the loopback
# from a WireGuard peer written in pure Python
# (python-mitmproxy-wireguard_tunnel.py): the handshake and the transport use
# the package's X25519, ChaCha20-Poly1305 and BLAKE2s (boringtun's, ring's
# under it), which must compute what any WireGuard computes. It runs without
# network on what build.sh left in $BENCH_SRC_DIR ($BENCH_CACHE_DIR: scratch
# space) and passes with exit status 0.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
src=$BENCH_SRC_DIR/mitmproxy_wireguard
wheel=$(ls "$src"/dist/*.whl 2>/dev/null | head -1)
[ -n "$wheel" ] || { echo "error: the build left no wheel in dist/"; exit 1; }
venv=$BENCH_CACHE_DIR/acceptance-venv
rm -rf "$venv"
"${TEST_PYTHON:-python3}" -m venv --system-site-packages "$venv"
"$venv/bin/pip" install -q --no-deps --no-index "$wheel"
cd "$BENCH_CACHE_DIR"
timeout 300 "$venv/bin/python" "$here/python-mitmproxy-wireguard_tunnel.py"
echo "PASS python-mitmproxy-wireguard"
