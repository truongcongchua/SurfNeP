"""Sinh test cho proj-framer. Chạy: python judge/judge.py gentests problems/proj-framer
Oracle độc lập: không mô phỏng bộ đệm mà phân tích cả luồng byte (kết quả không phụ thuộc cách chia mảnh)."""
MAXLINE = 4096
BUF = 8192
TRUNC = 1002


def H(b):
    return b.hex() if b else "."


def U(h):
    return b"" if h == "." else bytes.fromhex(h)


def show(b):
    out = []
    for c in b:
        if c == 10:
            out.append("\\n")
        elif c == 13:
            out.append("\\r")
        elif c == 0:
            out.append("\\0")
        elif c < 32 or c > 126:
            out.append("\\x%02x" % c)
        else:
            out.append(chr(c))
    return "".join(out)


def fnv(b):
    h = 1469598103934665603
    for x in b:
        h ^= x
        h = (h * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return h


def parse(stream, strip, discarding=False):
    """Trả (sự kiện, byte còn giữ, đang bỏ dòng dài?). Một dòng hợp lệ có LF ở vị trí <= 4095 tính từ đầu dòng."""
    events, pos = [], 0
    if discarding:
        lf = stream.find(b"\n")
        if lf < 0:
            return events, b"", True
        pos = lf + 1
    while pos < len(stream):
        window = stream[pos:pos + MAXLINE]
        lf = window.find(b"\n")
        if lf >= 0:
            line = stream[pos:pos + lf]
            if strip and line.endswith(b"\r"):
                line = line[:-1]
            events.append("LINE len=%d hash=%016x head=%s" % (len(line), fnv(line), show(line[:24])))
            pos += lf + 1
            continue
        if len(stream) - pos < MAXLINE:
            break
        events.append("TOOLONG")
        lf = stream.find(b"\n", pos)
        if lf < 0:
            return events, b"", True
        pos = lf + 1
    return events, stream[pos:], False


class Sim:
    def __init__(self):
        self.strip = False
        self.buf = b""
        self.discarding = False

    def drain(self):
        ev, rest, disc = parse(self.buf, self.strip, self.discarding)
        self.buf, self.discarding = rest, disc
        return ev


def expected(data):
    sim, out = Sim(), []
    for raw in data.decode().split("\n"):
        t = raw.split()
        if not t:
            continue
        c = t[0]
        if c == "INIT":
            sim = Sim()
            sim.strip = t[1] != "0"
        elif c in ("FEED", "FEEDN"):
            chunk = U(t[1]) if c == "FEED" else bytes([int(t[1], 16)]) * int(t[2])
            if len(chunk) > BUF - len(sim.buf):
                out.append("FEED %d free=%d" % (TRUNC, BUF - len(sim.buf)))
            else:
                sim.buf += chunk
                out.append("FEED 0 free=%d" % (BUF - len(sim.buf)))
        elif c == "DRAIN":
            out += sim.drain()
            out.append("NEED free=%d" % (BUF - len(sim.buf)))
        elif c in ("BYTES", "CHUNKS"):
            ev, rest, disc = parse(sim.buf + U(t[1] if c == "BYTES" else t[3]), sim.strip, sim.discarding)
            out += ev
            sim.buf, sim.discarding = rest, disc
            out.append("NEED free=%d" % (BUF - len(sim.buf)))
    return "\n".join(out) + "\n"


def case(*lines):
    return ("\n".join(lines) + "\n").encode()


def I(strip=0):
    return "INIT %d" % strip


def F(b):
    return "FEED " + H(b)


def FN(ch, n):
    return "FEEDN %02x %d" % (ord(ch), n)


D = "DRAIN"


def generate(rng):
    T = []
    T.append(("basic_one_line", case(I(), F(b"HELLO|1|1|hien\n"), D)))
    T.append(("basic_two_lines_one_feed", case(I(), F(b"PING|1\nPING|2\n"), D)))
    T.append(("basic_partial_then_rest", case(I(), F(b"LOGIN|2|hi"), D, F(b"en01|pw\n"), D)))
    T.append(("basic_crlf_stripped", case(I(1), F(b"PING|1\r\nPING|2\r\n"), D)))
    T.append(("basic_crlf_kept_by_client", case(I(0), F(b"RES|1|100|OK\r\n"), D)))
    T.append(("edge_empty_lines", case(I(), F(b"\n\n\na\n"), D, I(1), F(b"\r\n\n\r\n"), D)))
    T.append(("edge_strip_only_one_cr", case(I(1), F(b"a\r\r\n"), D, F(b"b\r\r\r\n"), D, F(b"\r\r\n"), D)))
    T.append(("edge_lone_cr_stays", case(I(1), F(b"abc\r"), D, F(b"\n"), D, F(b"x\ry\n"), D)))
    T.append(("edge_no_strip_keeps_cr", case(I(0), F(b"a\r\n\r\n\r\r\n"), D)))
    T.append(("edge_embedded_nul", case(I(), F(b"a\x00b\x00\n\x00\n"), D)))
    T.append(("edge_line_4095_ok", case(I(), FN("a", 4095), F(b"\n"), D)))
    T.append(("edge_line_4096_too_long", case(I(), FN("a", 4096), F(b"\n"), D)))
    T.append(("edge_line_4096_no_lf_too_long", case(I(), FN("a", 4096), D)))
    T.append(("edge_line_4095_waits", case(I(), FN("a", 4095), D, F(b"\n"), D)))
    T.append(("edge_cr_counts_toward_limit", case(
        I(1), FN("a", 4093), F(b"\r\n"), D, I(1), FN("a", 4094), F(b"\r\n"), D, I(1), FN("a", 4095), F(b"\r\n"), D,
        I(0), FN("a", 4094), F(b"\r\n"), D)))
    T.append(("edge_too_long_reported_once", case(I(), FN("a", 5000), D, D, FN("b", 100), D, F(b"\nok\n"), D)))
    T.append(("edge_too_long_then_next_line", case(I(), FN("a", 4100), F(b"\nPING|1\n"), D)))
    T.append(("edge_too_long_rest_arrives_later", case(I(), FN("a", 4096), D, FN("a", 3000), D, FN("a", 3000), D, F(b"zz\nOK\n"), D)))
    T.append(("edge_two_long_lines", case(I(), FN("a", 4096), F(b"\n"), FN("b", 4200), F(b"\nshort\n"), D)))
    T.append(("edge_full_buffer_no_lf", case(I(), FN("a", 8192), D, FN("a", 10), D, F(b"\nx\n"), D)))
    T.append(("edge_lf_after_window", case(I(), FN("a", 5000), F(b"\n"), FN("c", 100), D, F(b"\n"), D)))
    T.append(("edge_lf_exactly_at_window_end", case(I(), FN("a", 4096), F(b"\n"), D, FN("a", 4095), F(b"\n"), D)))
    T.append(("edge_free_size_tracking", case(I(), F(b"abc"), F(b"defg\n"), D, F(b"."), D, FN("x", 100), D)))
    T.append(("edge_feed_over_free_rejected", case(I(), FN("a", 8192), FN("b", 1), D, I(), FN("a", 5000), FN("b", 3193), FN("c", 3192), D)))
    T.append(("edge_feed_exact_free", case(I(), FN("a", 4000), FN("b", 4192), D, FN("c", 1), D)))
    T.append(("edge_feed_zero_bytes", case(I(), F(b""), D, F(b"a\n"), F(b""), D)))
    T.append(("edge_many_lines_fill_buffer", case(I(), F((b"line-xx\n") * 1024), D, F((b"y\n") * 4096), D)))
    T.append(("edge_free_after_lines_taken", case(I(), F(b"aaaa\nbbbb\ncc"), D, F(b"dd\n" * 100), D)))
    T.append(("edge_reinit_clears_state", case(I(), FN("a", 5000), D, I(), F(b"hello\n"), D, I(), F(b"par"), I(), F(b"x\n"), D)))
    stream = b"".join(b"LINE%d|%s\r\n" % (i, b"x" * (i % 7)) for i in range(40)) + b"y" * 4500 + b"\r\n" + b"END\r\n"
    T.append(("stream_byte_by_byte", case(I(1), "BYTES " + H(stream))))
    T.append(("stream_byte_by_byte_no_strip", case(I(0), "BYTES " + H(stream))))
    T.append(("stream_chunks_small", case(I(1), "CHUNKS 7 5 " + H(stream))))
    T.append(("stream_chunks_medium", case(I(1), "CHUNKS 11 300 " + H(stream))))
    T.append(("stream_chunks_large", case(I(0), "CHUNKS 13 4000 " + H(stream))))
    T.append(("stream_long_line_split_everywhere", case(I(1), "BYTES " + H(b"a" * 4095 + b"\nb" * 3 + b"c" * 4096 + b"\nd\n"))))
    T.append(("robust_all_byte_values", case(I(0), F(bytes(c for c in range(256) if c != 10) + b"\n"), D, I(1), F(bytes(c for c in range(256) if c != 10) + b"\r\n"), D)))
    for k in range(6):
        parts = []
        for _ in range(rng.randint(20, 60)):
            r = rng.random()
            if r < 0.08:
                body = bytes(rng.choice(b"abcxyz|%") for _ in range(rng.randint(4090, 4100)))
            elif r < 0.12:
                body = bytes(rng.choice(b"abc") for _ in range(rng.randint(4200, 6000)))
            else:
                body = bytes(rng.choice(b"abcdefXYZ|%01 \r\x00") for _ in range(rng.randint(0, 40)))
            parts.append(body + rng.choice([b"\n", b"\r\n", b"\n", b"\r\r\n"]))
        s = b"".join(parts)
        T.append(("robust_random_stream_%d" % k, case(I(rng.randint(0, 1)), "CHUNKS %d %d %s" % (rng.randint(1, 10 ** 6), rng.choice([1, 3, 64, 1000, 4000]), H(s)))))
    big = b"".join(bytes(rng.choice(b"abcdefgh|") for _ in range(rng.randint(0, 120))) + b"\r\n" for _ in range(1200))
    T.append(("stress_many_short_lines", case(I(1), "CHUNKS 99 2000 " + H(big))))
    T.append(("stress_byte_by_byte_long", case(I(1), "BYTES " + H(big[:30000]))))
    return T
