"""Sinh judge/proj/hmac_sha512.c: SHA-512 và HMAC-SHA512 tự viết (judge không có libssl; project thật dùng HMAC() của OpenSSL).
Các hằng số K (căn bậc ba) và H0 (căn bậc hai) được tính bằng số nguyên lớn của Python rồi ghi ra.

    python judge/proj/make_sha512.py
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def primes(n):
    out, k = [], 2
    while len(out) < n:
        if all(k % p for p in out):
            out.append(k)
        k += 1
    return out


def iroot(x, n):
    lo, hi = 0, 1 << (x.bit_length() // n + 2)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if mid ** n <= x:
            lo = mid
        else:
            hi = mid - 1
    return lo


def frac64(p, n):
    return iroot(p << (64 * n), n) & ((1 << 64) - 1)   # 64 bit đầu của phần thập phân của căn bậc n của p


def main():
    ps = primes(80)
    k = [frac64(p, 3) for p in ps]
    h = [frac64(p, 2) for p in ps[:8]]
    assert k[0] == 0x428a2f98d728ae22 and h[0] == 0x6a09e667f3bcc908, "hằng số sai"
    fmt = lambda xs: ",\n    ".join(", ".join("0x%016xULL" % x for x in xs[i:i + 2]) for i in range(0, len(xs), 2))
    code = f'''// SHA-512 và HMAC-SHA512 (RFC 6234, RFC 2104). Tự viết vì môi trường chấm không có OpenSSL; project thật gọi HMAC(EVP_sha512(), ...).
#include <stdint.h>
#include <string.h>

static const uint64_t SHA512_K[80] = {{
    {fmt(k)}
}};

static const uint64_t SHA512_H0[8] = {{
    {fmt(h)}
}};

#define ROR64(x, n) (((x) >> (n)) | ((x) << (64 - (n))))

static void sha512_block(uint64_t state[8], const unsigned char *block) {{
    uint64_t w[80];
    for (int i = 0; i < 16; i++) {{
        w[i] = 0;
        for (int j = 0; j < 8; j++) w[i] = (w[i] << 8) | block[i * 8 + j];
    }}
    for (int i = 16; i < 80; i++) {{
        uint64_t s0 = ROR64(w[i - 15], 1) ^ ROR64(w[i - 15], 8) ^ (w[i - 15] >> 7);
        uint64_t s1 = ROR64(w[i - 2], 19) ^ ROR64(w[i - 2], 61) ^ (w[i - 2] >> 6);
        w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }}
    uint64_t a = state[0], b = state[1], c = state[2], d = state[3], e = state[4], f = state[5], g = state[6], h = state[7];
    for (int i = 0; i < 80; i++) {{
        uint64_t s1 = ROR64(e, 14) ^ ROR64(e, 18) ^ ROR64(e, 41);
        uint64_t ch = (e & f) ^ (~e & g);
        uint64_t t1 = h + s1 + ch + SHA512_K[i] + w[i];
        uint64_t s0 = ROR64(a, 28) ^ ROR64(a, 34) ^ ROR64(a, 39);
        uint64_t maj = (a & b) ^ (a & c) ^ (b & c);
        uint64_t t2 = s0 + maj;
        h = g; g = f; f = e; e = d + t1; d = c; c = b; b = a; a = t1 + t2;
    }}
    state[0] += a; state[1] += b; state[2] += c; state[3] += d; state[4] += e; state[5] += f; state[6] += g; state[7] += h;
}}

static void sha512(const unsigned char *msg, size_t len, unsigned char out[64]) {{
    uint64_t state[8];
    memcpy(state, SHA512_H0, sizeof(state));
    size_t full = len / 128;
    for (size_t i = 0; i < full; i++) sha512_block(state, msg + i * 128);
    unsigned char tail[256];
    size_t rest = len - full * 128;
    memset(tail, 0, sizeof(tail));
    memcpy(tail, msg + full * 128, rest);
    tail[rest] = 0x80;
    size_t tail_len = rest < 112 ? 128 : 256;
    uint64_t bits = (uint64_t)len * 8;
    for (int i = 0; i < 8; i++) tail[tail_len - 1 - i] = (unsigned char)(bits >> (8 * i));
    for (size_t off = 0; off < tail_len; off += 128) sha512_block(state, tail + off);
    for (int i = 0; i < 8; i++)
        for (int j = 0; j < 8; j++) out[i * 8 + j] = (unsigned char)(state[i] >> (56 - 8 * j));
}}

static void hmac_sha512(const unsigned char *key, size_t key_len, const unsigned char *msg, size_t msg_len, unsigned char out[64]) {{
    unsigned char k[128], inner_pad[128], outer_pad[128], inner[64];
    memset(k, 0, sizeof(k));
    if (key_len > 128) sha512(key, key_len, k);
    else memcpy(k, key, key_len);
    for (int i = 0; i < 128; i++) {{
        inner_pad[i] = k[i] ^ 0x36;
        outer_pad[i] = k[i] ^ 0x5c;
    }}
    size_t total = 128 + msg_len;
    unsigned char *buffer = malloc(total > 192 ? total : 192);
    memcpy(buffer, inner_pad, 128);
    memcpy(buffer + 128, msg, msg_len);
    sha512(buffer, total, inner);
    memcpy(buffer, outer_pad, 128);
    memcpy(buffer + 128, inner, 64);
    sha512(buffer, 192, out);
    free(buffer);
}}
'''
    with open(os.path.join(HERE, "hmac_sha512.c"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(code)
    # bản cho harness bài proj-vnpay-sign: hmac_sha512 phải có liên kết ngoài để bài nộp gọi được
    exported = code.replace("static void hmac_sha512(", "void hmac_sha512(")
    target = os.path.join(HERE, "..", "..", "problems", "proj-vnpay-sign", "tests")
    os.makedirs(target, exist_ok=True)
    with open(os.path.join(target, "hmac_sha512.c"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(exported)
    print("ghi hmac_sha512.c")


if __name__ == "__main__":
    main()
