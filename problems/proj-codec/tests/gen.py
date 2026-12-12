"""Sinh test cho proj-codec. Chạy: python judge/judge.py gentests problems/proj-codec
Oracle độc lập viết lại theo docs/protocol.md mục 3-4 (không nhìn solution.c); dữ liệu viết bằng hex ("." = rỗng)."""
import random

MAX_LINE = 4096
MAX_FIELDS = 64
BAD, TOOMANY, TOOLONG, TRUNC = 300, 302, 303, 1002


def H(b):
    return b.hex() if b else "."


def U(h):
    return b"" if h == "." else bytes.fromhex(h)


def show(b):
    out = []
    for c in b:
        out.append("\\n" if c == 10 else ("\\x%02x" % c if c < 32 or c > 126 else chr(c)))
    return "".join(out)


def fnv(b):
    h = 1469598103934665603
    for x in b:
        h ^= x
        h = (h * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return h


def decode(field):
    out, i = bytearray(), 0
    while i < len(field):
        if field[i] != 0x25:
            out.append(field[i])
            i += 1
            continue
        hx = field[i + 1:i + 3]
        if len(hx) < 2 or any(chr(c) not in "0123456789abcdefABCDEF" for c in hx):
            return None
        v = int(hx.decode(), 16)
        if v == 0:
            return None
        out.append(v)
        i += 3
    return bytes(out)


def split(line, mx):
    fields = []
    for raw in line.split(b"|"):
        if len(fields) == mx:
            return TOOMANY, None
        d = decode(raw)
        if d is None:
            return BAD, None
        fields.append(d)
    return 0, fields


def escape(field):
    out = bytearray()
    for c in field:
        if c in (0x25, 0x7C) or c < 0x20 or c == 0x7F:
            out += b"%%%02X" % c
        else:
            out.append(c)
    return bytes(out)


def fields_text(fields):
    return " n=%d %s" % (len(fields), ",".join(H(f) for f in fields)) if fields else " n=0"


def join(fields, outsize):
    body = b"|".join(escape(f) for f in fields)
    limit = min(outsize, MAX_LINE + 1)
    if len(body) + 2 > limit:
        return TOOLONG, None
    return 0, body + b"\n"


def join_text(tag, st, line):
    if st != 0:
        return "%s %d" % (tag, st)
    text = "%s 0 len=%d hash=%016x" % (tag, len(line), fnv(line))
    if len(line) <= 80:
        text += " text=" + show(line)
    return text


def expected(data):
    out = []
    for raw in data.decode().split("\n"):
        t = raw.split()
        if not t:
            continue
        if t[0] == "SPLIT":
            st, fields = split(U(t[2]), int(t[1]))
            out.append("SPLIT %d" % st + (fields_text(fields) if st == 0 else ""))
        elif t[0] == "ESC":
            outsize, field = int(t[1]), U(t[2])
            e = escape(field)
            if outsize == 0 or len(e) + 1 > outsize:
                out.append("ESC %d" % TRUNC)
            else:
                out.append("ESC 0 " + H(e))
        elif t[0] == "JOIN":
            st, line = join([U(x) for x in t[2:]], int(t[1]))
            out.append(join_text("JOIN", st, line))
        elif t[0] == "ROUND":
            fields = [U(x) for x in t[1:]]
            st, line = join(fields, 8192)
            text = join_text("ROUND", st, line)
            if st == 0:
                st2, back = split(line[:-1], MAX_FIELDS)
                text += " split=%d" % st2 + (fields_text(back) if st2 == 0 else "")
            out.append(text)
    return "\n".join(out) + "\n"


def S(mx, raw):
    return "SPLIT %d %s" % (mx, H(raw))


def E(size, raw):
    return "ESC %d %s" % (size, H(raw))


def J(size, *fields):
    return "JOIN %d %s" % (size, " ".join(H(f) for f in fields))


def R(*fields):
    return "ROUND " + " ".join(H(f) for f in fields)


def case(*lines):
    return ("\n".join(lines) + "\n").encode()


def rand_field(rng, maxlen=12, nul=False):
    pool = list(range(1, 256)) if not nul else list(range(256))
    weights = [8 if c in (0x25, 0x7C, 0x0A, 0x0D) else 1 for c in pool]
    return bytes(rng.choices(pool, weights, k=rng.randint(0, maxlen)))


def generate(rng):
    T = []
    T.append(("basic_split_plain", case(S(64, b"LOGIN|2|hien01|pw123456"), S(64, b"PING|9"), S(64, b"QUIT"))))
    T.append(("basic_split_decode", case(S(64, b"a%7Cb|c%25d"), S(64, b"x%0Ay"), S(64, b"%41%42%43"), S(64, b"a%7cb"))))
    T.append(("basic_escape", case(E(64, b"hello"), E(64, b"a|b"), E(64, b"100%"), E(64, b"line1\nline2"), E(64, b"\xc3\xa9"))))
    T.append(("basic_join", case(J(256, b"RES", b"1", b"100", b"OK"), J(256, b"a", b"b|c", b"%"), J(256, b"x"))))
    T.append(("basic_roundtrip", case(R(b"a", b"b|c", b"d%e"), R(b"RES", b"7", b"100", b"xin chao\n"), R(b"", b"", b""))))
    T.append(("edge_split_empty_fields", case(S(64, b""), S(64, b"|"), S(64, b"||"), S(64, b"a|"), S(64, b"|a"), S(64, b"a||b"))))
    T.append(("edge_split_bad_percent", case(
        S(64, b"%"), S(64, b"%4"), S(64, b"%4G"), S(64, b"%G4"), S(64, b"a%"), S(64, b"%%41"), S(64, b"a%4|b"), S(64, b"ok|%zz"),
        S(64, b"% 4"), S(64, b"%+4"), S(64, b"%-4"), S(64, b"%\t4"), S(64, b"%4 "), S(64, b"%0x"))))
    T.append(("edge_split_percent00", case(
        S(64, b"%00"), S(64, b"a%00b"), S(64, b"ok|%00"), S(64, b"%000"), S(64, b"%01"), S(64, b"%1F"), S(64, b"%FF"))))
    T.append(("edge_split_escaped_pipe", case(S(64, b"a%7Cb"), S(64, b"%7C%7C"), S(64, b"%7C|%7C"), S(64, b"%257C"))))
    T.append(("edge_split_double_decode", case(S(64, b"%2541"), S(64, b"%25%25"), S(64, b"%2500"))))
    T.append(("edge_split_utf8", case(S(64, "Hà Nội|Đà Nẵng".encode()), S(64, b"%C3%A9"), S(64, b"\xff\xfe|\x80"))))
    f64 = b"|".join(b"f%d" % i for i in range(64))
    f65 = b"|".join(b"f%d" % i for i in range(65))
    T.append(("edge_split_64_65_fields", case(
        S(64, f64), S(64, f65), S(64, b"|" * 63), S(64, b"|" * 64), S(64, f65.replace(b"f1|", b"f%|", 1)),
        S(64, f65[:-2] + b"%q"))))
    T.append(("edge_split_small_max", case(S(3, b"a|b|c"), S(3, b"a|b|c|d"), S(1, b"abc"), S(1, b"a|b"), S(0, b""), S(0, b"abc"))))
    T.append(("edge_split_first_error_wins", case(S(2, b"%zz|b|c"), S(2, b"a|b|%zz"), S(2, b"a|%zz|c"), S(64, b"%zz|%00"))))
    T.append(("edge_escape_all_specials", case(*[E(16, bytes([c])) for c in list(range(1, 32)) + [0x7F, 0x25, 0x7C, 0x80, 0xFF, 0x20, 0x7E]])))
    T.append(("edge_escape_uppercase_hex", case(E(16, b"\n\x1f\x7f|%"), E(16, b"\x0b\x0c"), E(16, b"\x0a\x0d\x09"))))
    T.append(("edge_escape_sizes", case(*[E(n, b"abc") for n in range(0, 7)])))
    T.append(("edge_escape_sizes_special", case(*[E(n, b"|") for n in range(0, 6)] + [E(n, b"a%") for n in range(0, 7)])))
    T.append(("edge_escape_empty", case(E(0, b""), E(1, b""), E(2, b""))))
    T.append(("edge_escape_exact_fit", case(E(8, b"abcdefg"), E(7, b"abcdefg"), E(10, b"abc||ccc"), E(11, b"abc||ccc"), E(9, b"ab\x01cc"), E(10, b"ab\x01cc"))))
    T.append(("edge_join_zero_fields", case(J(1), J(2), J(3), J(0), J(4097), J(8192))))
    T.append(("edge_join_empty_fields", case(J(16, b""), J(16, b"", b""), J(16, b"", b"", b""), J(2, b""), J(3, b""))))
    T.append(("edge_join_exact_outsize", case(*[J(n, b"abc", b"d") for n in range(3, 9)])))
    T.append(("edge_join_escape_growth", case(*[J(n, b"|") for n in range(0, 8)] + [J(8, b"a|b"), J(7, b"a|b")])))
    T.append(("edge_join_limit_4096", case(
        J(8192, b"a" * 4094), J(8192, b"a" * 4095), J(8192, b"a" * 4096), J(8192, b"a" * 4097),
        J(4097, b"a" * 4095), J(4097, b"a" * 4096), J(5000, b"a" * 4095), J(4096, b"a" * 4094), J(4096, b"a" * 4095))))
    T.append(("edge_join_limit_with_separators", case(
        J(8192, b"a" * 2000, b"b" * 2094), J(8192, b"a" * 2000, b"b" * 2095), J(8192, b"a" * 2000, b"b" * 2096),
        J(8192, *[b"x" * 63] * 64), J(8192, *[b"x" * 64] * 64))))
    T.append(("edge_join_limit_with_escapes", case(
        J(8192, b"|" * 1364), J(8192, b"|" * 1365), J(8192, b"|" * 1366), J(8192, b"%" * 1365, b"a"), J(8192, b"\n" * 1365))))
    T.append(("edge_join_many_fields", case(J(1024, *[b"f%d" % i for i in range(64)]), J(1024, *[b"f%d" % i for i in range(70)]),
                                            J(8192, *[b""] * 200))))
    T.append(("edge_join_utf8_untouched", case(J(64, "Hà Nội".encode(), "Đà Nẵng".encode()), J(64, b"\xff\xfe\x80"))))
    T.append(("edge_roundtrip_specials", case(R(bytes(range(1, 256))), R(b"%7C", b"%25", b"%%"), R(b"|", b"||", b"|||"),
                                              R(b"\r\n"), R(b"a\x7fb"))))
    T.append(("edge_roundtrip_64_fields", case(R(*[b"f%d" % i for i in range(64)]), R(*[b"f%d" % i for i in range(65)]), R())))
    for k in range(6):
        lines = []
        for _ in range(40):
            kind = rng.choice(["split", "esc", "join", "round"])
            if kind == "split":
                raw = b"|".join(rand_field(rng).replace(b"%", b"%25") if rng.random() < 0.7 else rand_field(rng) for _ in range(rng.randint(1, 8)))
                raw = raw.replace(b"\x00", b"")
                lines.append(S(rng.choice([64, 4, 8]), raw))
            elif kind == "esc":
                lines.append(E(rng.randint(0, 40), rand_field(rng, 15)))
            elif kind == "join":
                lines.append(J(rng.choice([8, 16, 32, 64, 8192]), *[rand_field(rng, 10) for _ in range(rng.randint(0, 6))]))
            else:
                lines.append(R(*[rand_field(rng, 10) for _ in range(rng.randint(0, 8))]))
        T.append(("robust_random_%d" % k, case(*lines)))
    big = []
    for _ in range(300):
        big.append(J(rng.choice([64, 4097, 8192]), *[rand_field(rng, 30) for _ in range(rng.randint(0, 10))]))
        big.append(R(*[rand_field(rng, 200) for _ in range(rng.randint(0, 20))]))
        big.append(S(64, b"|".join(rand_field(rng, 20).replace(b"%", b"%25").replace(b"|", b"%7C") for _ in range(rng.randint(1, 70)))))
    T.append(("stress_many_commands", case(*big)))
    return T
