"""A WireGuard peer in pure Python for the acceptance test of
python-mitmproxy-wireguard: it starts the package's server on the loopback,
makes a handshake with it (Noise_IKpsk2_25519_ChaChaPoly_BLAKE2s, as the
WireGuard whitepaper gives it), and sends a UDP datagram and a TCP connection
through the tunnel; the server's callbacks answer each in upper case, which
the peer decrypts and checks.

The cryptography is the standard library's BLAKE2s and HMAC, and X25519
(RFC 7748) and ChaCha20-Poly1305 (RFC 8439) written here, checked against
their RFCs' test vectors first: the peer depends on nothing the package or
its build provides, so the tunnel works only when the package's own X25519,
ChaCha20-Poly1305 and BLAKE2s (boringtun's, and ring's under it) compute
what any WireGuard computes.

Usage: python python-mitmproxy-wireguard_tunnel.py (exit status 0: passed)"""
import asyncio
import hashlib
import hmac
import os
import socket
import struct
import sys
import time

# --- X25519 (RFC 7748) ---------------------------------------------------

P = 2**255 - 19
A24 = 121665


def _decode_scalar(k: bytes) -> int:
    b = bytearray(k)
    b[0] &= 248
    b[31] &= 127
    b[31] |= 64
    return int.from_bytes(b, "little")


def x25519(k: bytes, u: bytes) -> bytes:
    scalar = _decode_scalar(k)
    x1 = int.from_bytes(u, "little") & ((1 << 255) - 1)
    x2, z2, x3, z3, swap = 1, 0, x1, 1, 0
    for t in reversed(range(255)):
        bit = (scalar >> t) & 1
        swap ^= bit
        if swap:
            x2, x3, z2, z3 = x3, x2, z3, z2
        swap = bit
        a, b = (x2 + z2) % P, (x2 - z2) % P
        aa, bb = a * a % P, b * b % P
        e = (aa - bb) % P
        c, d = (x3 + z3) % P, (x3 - z3) % P
        da, cb = d * a % P, c * b % P
        x3 = (da + cb) ** 2 % P
        z3 = x1 * (da - cb) ** 2 % P
        x2 = aa * bb % P
        z2 = e * (aa + A24 * e) % P
    if swap:
        x2, z2 = x3, z3
    return (x2 * pow(z2, P - 2, P) % P).to_bytes(32, "little")


def x25519_public(k: bytes) -> bytes:
    return x25519(k, (9).to_bytes(32, "little"))


# --- ChaCha20-Poly1305 (RFC 8439) -----------------------------------------

def _rotl(v, n):
    return ((v << n) & 0xFFFFFFFF) | (v >> (32 - n))


def _quarter(s, a, b, c, d):
    s[a] = (s[a] + s[b]) & 0xFFFFFFFF; s[d] = _rotl(s[d] ^ s[a], 16)
    s[c] = (s[c] + s[d]) & 0xFFFFFFFF; s[b] = _rotl(s[b] ^ s[c], 12)
    s[a] = (s[a] + s[b]) & 0xFFFFFFFF; s[d] = _rotl(s[d] ^ s[a], 8)
    s[c] = (s[c] + s[d]) & 0xFFFFFFFF; s[b] = _rotl(s[b] ^ s[c], 7)


def chacha20_block(key: bytes, counter: int, nonce: bytes) -> bytes:
    state = ([0x61707865, 0x3320646E, 0x79622D32, 0x6B206574] + list(struct.unpack("<8I", key)) +
             [counter] + list(struct.unpack("<3I", nonce)))
    s = list(state)
    for _ in range(10):
        _quarter(s, 0, 4, 8, 12); _quarter(s, 1, 5, 9, 13); _quarter(s, 2, 6, 10, 14); _quarter(s, 3, 7, 11, 15)
        _quarter(s, 0, 5, 10, 15); _quarter(s, 1, 6, 11, 12); _quarter(s, 2, 7, 8, 13); _quarter(s, 3, 4, 9, 14)
    return struct.pack("<16I", *((x + y) & 0xFFFFFFFF for x, y in zip(s, state)))


def chacha20(key: bytes, counter: int, nonce: bytes, data: bytes) -> bytes:
    out = bytearray()
    for i in range(0, len(data), 64):
        block = chacha20_block(key, counter + i // 64, nonce)
        out += bytes(a ^ b for a, b in zip(data[i:i + 64], block))
    return bytes(out)


def poly1305(key: bytes, msg: bytes) -> bytes:
    r = int.from_bytes(key[:16], "little") & 0x0FFFFFFC0FFFFFFC0FFFFFFC0FFFFFFF
    s = int.from_bytes(key[16:], "little")
    p, acc = (1 << 130) - 5, 0
    for i in range(0, len(msg), 16):
        n = int.from_bytes(msg[i:i + 16] + b"\x01", "little")
        acc = (acc + n) * r % p
    return ((acc + s) & ((1 << 128) - 1)).to_bytes(16, "little")


def _pad16(b: bytes) -> bytes:
    return b"\x00" * (-len(b) % 16)


def _aead_tag(key: bytes, nonce: bytes, aad: bytes, ct: bytes) -> bytes:
    otk = chacha20_block(key, 0, nonce)[:32]
    mac_data = aad + _pad16(aad) + ct + _pad16(ct) + struct.pack("<QQ", len(aad), len(ct))
    return poly1305(otk, mac_data)


def aead_encrypt(key: bytes, nonce: bytes, plaintext: bytes, aad: bytes) -> bytes:
    ct = chacha20(key, 1, nonce, plaintext)
    return ct + _aead_tag(key, nonce, aad, ct)


def aead_decrypt(key: bytes, nonce: bytes, data: bytes, aad: bytes) -> bytes:
    ct, tag = data[:-16], data[-16:]
    if not hmac.compare_digest(_aead_tag(key, nonce, aad, ct), tag):
        raise ValueError("ChaCha20-Poly1305: authentication failed")
    return chacha20(key, 1, nonce, ct)


def self_test() -> None:
    """The RFCs' test vectors (RFC 7748 5.2 and 6.1, RFC 8439 2.8.2)."""
    h = bytes.fromhex
    assert x25519(h("a546e36bf0527c9d3b16154b82465edd62144c0ac1fc5a18506a2244ba449ac4"),
                  h("e6db6867583030db3594c1a424b15f7c726624ec26b3353b10a903a6d0ab1c4c")) == \
        h("c3da55379de9c6908e94ea4df28d084f32eccf03491c71f754b4075577a28552"), "X25519"
    alice = h("77076d0a7318a57d3c16c17251b26645df4c2f87ebc0992ab177fba51db92c2a")
    bob = h("5dab087e624a8a4b79e17f8b83800ee66f3bb1292618b6fd1c2f8b27ff88e0eb")
    assert x25519_public(alice) == h("8520f0098930a754748b7ddcb43ef75a0dbf3a0d26381af4eba4a98eaa9b4e6a"), "X25519"
    assert x25519(alice, x25519_public(bob)) == \
        h("4a5d9d5ba4ce2de1728e3bf480350f25e07e21c947d19e3376f09b3c1e161742"), "X25519 shared secret"
    key = h("808182838485868788898a8b8c8d8e8f909192939495969798999a9b9c9d9e9f")
    nonce = h("070000004041424344454647")
    aad = h("50515253c0c1c2c3c4c5c6c7")
    pt = (b"Ladies and Gentlemen of the class of '99: If I could offer you only one tip for the "
          b"future, sunscreen would be it.")
    out = aead_encrypt(key, nonce, pt, aad)
    assert out[:16] == h("d31a8d34648e60db7b86afbc53ef7ec2"), "ChaCha20"
    assert out[-16:] == h("1ae10b594f09e26a7e902ecbd0600691"), "Poly1305"
    assert aead_decrypt(key, nonce, out, aad) == pt


# --- WireGuard (the whitepaper's section 5) ---------------------------------

CONSTRUCTION = b"Noise_IKpsk2_25519_ChaChaPoly_BLAKE2s"
IDENTIFIER = b"WireGuard v1 zx2c4 Jason@zx2c4.com"
LABEL_MAC1 = b"mac1----"


def HASH(data: bytes) -> bytes:
    return hashlib.blake2s(data).digest()


def MAC(key: bytes, data: bytes) -> bytes:
    return hashlib.blake2s(data, digest_size=16, key=key).digest()


def HMAC(key: bytes, data: bytes) -> bytes:
    return hmac.new(key, data, hashlib.blake2s).digest()


def KDF(n: int, key: bytes, data: bytes) -> list:
    t0 = HMAC(key, data)
    out, prev = [], b""
    for i in range(1, n + 1):
        prev = HMAC(t0, prev + bytes([i]))
        out.append(prev)
    return out


def nonce(counter: int) -> bytes:
    return b"\x00" * 4 + struct.pack("<Q", counter)


def tai64n() -> bytes:
    now = time.time()
    return struct.pack(">QI", 0x400000000000000A + int(now), int((now % 1) * 1e9))


class Peer:
    """The initiator: a handshake, then transport data messages."""

    def __init__(self, static_private: bytes, responder_public: bytes, sock: socket.socket):
        self.s_priv, self.s_pub = static_private, x25519_public(static_private)
        self.r_pub, self.sock = responder_public, sock
        self.index = int.from_bytes(os.urandom(4), "little")

    def handshake(self) -> None:
        c = HASH(CONSTRUCTION)
        h = HASH(HASH(c + IDENTIFIER) + self.r_pub)
        e_priv = os.urandom(32)
        e_pub = x25519_public(e_priv)
        c = KDF(1, c, e_pub)[0]
        h = HASH(h + e_pub)
        c, k = KDF(2, c, x25519(e_priv, self.r_pub))
        enc_static = aead_encrypt(k, nonce(0), self.s_pub, h)
        h = HASH(h + enc_static)
        c, k = KDF(2, c, x25519(self.s_priv, self.r_pub))
        enc_time = aead_encrypt(k, nonce(0), tai64n(), h)
        h = HASH(h + enc_time)
        msg = struct.pack("<I", 1) + struct.pack("<I", self.index) + e_pub + enc_static + enc_time
        msg += MAC(HASH(LABEL_MAC1 + self.r_pub), msg) + b"\x00" * 16
        self.sock.send(msg)

        resp = self.sock.recv(2048)
        if len(resp) != 92 or resp[0] != 2:
            raise RuntimeError(f"no handshake response: {resp[:8].hex()} ({len(resp)} bytes)")
        sender, receiver = struct.unpack("<II", resp[4:12])
        if receiver != self.index:
            raise RuntimeError("the handshake response is for another index")
        if MAC(HASH(LABEL_MAC1 + self.s_pub), resp[:60]) != resp[60:76]:
            raise RuntimeError("the handshake response's mac1 is wrong")
        er_pub, enc_empty = resp[12:44], resp[44:60]
        c = KDF(1, c, er_pub)[0]
        h = HASH(h + er_pub)
        c = KDF(1, c, x25519(e_priv, er_pub))[0]
        c = KDF(1, c, x25519(self.s_priv, er_pub))[0]
        c, tau, k = KDF(3, c, b"\x00" * 32)   # no preshared key
        h = HASH(h + tau)
        aead_decrypt(k, nonce(0), enc_empty, h)   # authenticates the responder
        self.send_key, self.recv_key = KDF(2, c, b"")
        self.peer_index, self.counter = sender, 0

    def send_packet(self, packet: bytes) -> None:
        padded = packet + b"\x00" * (-len(packet) % 16)
        msg = struct.pack("<IIQ", 4, self.peer_index, self.counter)
        msg += aead_encrypt(self.send_key, nonce(self.counter), padded, b"")
        self.counter += 1
        self.sock.send(msg)

    def recv_packet(self) -> bytes:
        """The next IP packet from the responder (keepalives skipped)."""
        while True:
            msg = self.sock.recv(65536)
            if msg[0] != 4:
                continue
            receiver, counter = struct.unpack("<IQ", msg[4:16])
            if receiver != self.index:
                raise RuntimeError("a data message for another index")
            packet = aead_decrypt(self.recv_key, nonce(counter), msg[16:], b"")
            if packet:
                return packet[:struct.unpack(">H", packet[2:4])[0]]   # the IPv4 total length


# --- IPv4, UDP and TCP --------------------------------------------------------

CLIENT_IP, SERVER_IP = bytes([10, 0, 0, 1]), bytes([10, 0, 0, 42])


def checksum(data: bytes) -> int:
    data += b"\x00" * (len(data) % 2)
    s = sum(struct.unpack(f">{len(data) // 2}H", data))
    while s >> 16:
        s = (s & 0xFFFF) + (s >> 16)
    return ~s & 0xFFFF


def ipv4(proto: int, payload: bytes, src=CLIENT_IP, dst=SERVER_IP) -> bytes:
    header = struct.pack(">BBHHHBBH4s4s", 0x45, 0, 20 + len(payload), 0x1234, 0x4000, 64, proto, 0, src, dst)
    return header[:10] + struct.pack(">H", checksum(header)) + header[12:] + payload


def l4_checksum(proto: int, segment: bytes, src=CLIENT_IP, dst=SERVER_IP) -> int:
    return checksum(src + dst + struct.pack(">BBH", 0, proto, len(segment)) + segment)


def udp(sport: int, dport: int, data: bytes) -> bytes:
    seg = struct.pack(">HHHH", sport, dport, 8 + len(data), 0) + data
    return ipv4(17, seg[:6] + struct.pack(">H", l4_checksum(17, seg)) + seg[8:])


def tcp(sport: int, dport: int, seq: int, ack: int, flags: int, data: bytes = b"") -> bytes:
    seg = struct.pack(">HHIIBBHHH", sport, dport, seq, ack, 5 << 4, flags, 64240, 0, 0) + data
    return ipv4(6, seg[:16] + struct.pack(">H", l4_checksum(6, seg)) + seg[18:])


def parse(packet: bytes) -> tuple:
    """(protocol, layer 4 header and data) of an IPv4 packet, its checksums checked."""
    ihl = (packet[0] & 0x0F) * 4
    if packet[0] >> 4 != 4 or checksum(packet[:ihl]) != 0:
        raise RuntimeError(f"not a valid IPv4 packet: {packet[:20].hex()}")
    proto, seg = packet[9], packet[ihl:]
    if l4_checksum(proto, seg, packet[12:16], packet[16:20]) != 0:
        raise RuntimeError(f"wrong layer 4 checksum: {packet.hex()}")
    return proto, seg


SYN, ACK, PSH = 0x02, 0x10, 0x08


def client(peer: Peer) -> None:
    peer.handshake()
    print("handshake done")

    peer.send_packet(udp(40000, 7777, b"hello udp"))
    while True:
        proto, seg = parse(peer.recv_packet())
        if proto == 17:
            break
    if seg[8:] != b"HELLO UDP":
        raise RuntimeError(f"wrong UDP answer: {seg[8:]!r}")
    print("UDP through the tunnel: answered", seg[8:].decode())

    seq = 1000
    peer.send_packet(tcp(40001, 80, seq, 0, SYN))
    while True:
        proto, seg = parse(peer.recv_packet())
        if proto == 6 and seg[13] & (SYN | ACK) == SYN | ACK:
            break
    server_seq = struct.unpack(">I", seg[4:8])[0]
    peer.send_packet(tcp(40001, 80, seq + 1, server_seq + 1, ACK | PSH, b"hello world!"))
    data = b""
    while len(data) < 12:
        proto, seg = parse(peer.recv_packet())
        if proto == 6:
            data += seg[(seg[12] >> 4) * 4:]
    if data != b"HELLO WORLD!":
        raise RuntimeError(f"wrong TCP answer: {data!r}")
    print("TCP through the tunnel: answered", data.decode())


async def main() -> int:
    import mitmproxy_wireguard as wg

    self_test()
    print("X25519 and ChaCha20-Poly1305 of this peer: the RFCs' test vectors pass")

    server_key = wg.genkey()
    import base64
    server_private = base64.b64decode(server_key)
    server_public = base64.b64decode(wg.pubkey(server_key))
    if x25519_public(server_private) != server_public:
        raise RuntimeError("mitmproxy_wireguard.pubkey disagrees with RFC 7748's X25519")
    client_private = os.urandom(32)
    client_public = base64.b64encode(x25519_public(client_private)).decode()

    server = None

    async def handle_connection(stream):
        data = await stream.read(4096)
        stream.write(data.upper())
        await stream.drain()
        stream.close()

    def receive_datagram(data, src_addr, dst_addr):
        server.send_datagram(data.upper(), dst_addr, src_addr)

    server = await wg.start_server("127.0.0.1", 0, server_key, [client_public],
                                   handle_connection, receive_datagram)
    port = server.getsockname()[1]
    print(f"server on 127.0.0.1:{port}")
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(10)
    sock.connect(("127.0.0.1", port))
    try:
        await asyncio.wait_for(asyncio.to_thread(client, Peer(client_private, server_public, sock)), 60)
    finally:
        sock.close()
        server.close()
        await server.wait_closed()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
