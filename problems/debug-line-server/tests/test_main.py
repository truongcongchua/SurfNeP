# Thiết kế: docs/TEST-DESIGN.md. Bộ chấm đóng vai client; server của bài nộp trả lời LIST / GET <id> / QUIT theo dòng.
import time

from njlib import WA, Fail, cases, group, sample, timeout

CATALOG = [(b"P01", b"Mouse", 100000, 10), (b"P02", b"Keyboard", 200000, 20), (b"P03", b"Monitor", 2000000, 5)]


def item(p):
    return b"%s|%s|%d|%d" % (p[0], p[1], p[2], p[3])


BLOCK = b"200 OK\n" + b"".join(item(p) + b"\n" for p in CATALOG) + b"END\n"


def expected(raw):
    """Phản hồi mong đợi cho một dòng (bytes, không gồm '\\n'); bỏ MỘT '\\r' cuối dòng nếu có."""
    line = raw[:-1] if raw.endswith(b"\r") else raw
    if line == b"LIST":
        return BLOCK
    if line == b"QUIT":
        return b"BYE\n"
    if line.startswith(b"GET ") and len(line) > 4 and b" " not in line[4:]:
        for p in CATALOG:
            if p[0] == line[4:]:
                return b"200 OK " + item(p) + b"\n"
        return b"404 NOT_FOUND\n"
    return b"400 BAD_REQUEST\n"


def model(lines):
    """(phản hồi, có đóng kết nối không) cho danh sách dòng; dừng ở QUIT."""
    out = b""
    for ln in lines:
        out += expected(ln)
        if (ln[:-1] if ln.endswith(b"\r") else ln) == b"QUIT":
            return out, True
    return out, False


def roundtrip(c, raw):
    """Gửi một dòng (kèm '\\n') rồi đợi đúng phản hồi."""
    c.send(raw + b"\n")
    c.expect_bytes(expected(raw), timeout=1.5)


POOL = [b"LIST", b"GET P01", b"GET P02", b"GET P03", b"GET P99", b"GET p01", b"", b" ", b"list", b"HELLO", b"GET", b"GET ",
        b"GET  P01", b"GET P01 x", b"LIST x", b" LIST", b"LIST ", b"LIST\r", b"GET P02\r", b"QUITE", b"quit", b"\xff\xfe", b"A" * 300]


def rand_commands(rng, n):
    return [rng.choice(POOL) for _ in range(n)]


# ---------------- sample ----------------

@sample
def test_list_and_get(ctx):
    """LIST trả khối tới END; GET một sản phẩm có và không có; QUIT thì BYE rồi đóng"""
    c = ctx.connect()
    c.send(b"LIST\n")
    c.expect_bytes(BLOCK)
    c.send(b"GET P02\n")
    c.expect_bytes(b"200 OK P02|Keyboard|200000|20\n")
    c.send(b"GET P99\n")
    c.expect_bytes(b"404 NOT_FOUND\n")
    c.send(b"QUIT\n")
    c.expect_bytes(b"BYE\n")
    c.expect_closed(timeout=1.5)


@sample
def test_bad_request(ctx):
    """Lệnh lạ và dòng trống thì 400 BAD_REQUEST, kết nối vẫn dùng tiếp được"""
    c = ctx.connect()
    roundtrip(c, b"HELLO")
    roundtrip(c, b"")
    roundtrip(c, b"LIST")


# ---------------- basic ----------------

@group("basic")
@cases((b"P01",), (b"P02",), (b"P03",), title="GET {0!r}: có trong danh mục")
def test_get_found(ctx, pid):
    c = ctx.connect()
    roundtrip(c, b"GET " + pid)


@group("basic")
@cases((b"P99",), (b"p01",), (b"P1",), (b"P011",), (b"P0",), (b"P01\t",), (b"1",), title="GET {0!r}: không có thì 404")
def test_get_not_found(ctx, pid):
    c = ctx.connect()
    roundtrip(c, b"GET " + pid)


@group("basic")
@cases((b"",), (b" ",), (b"list",), (b"List",), (b"LIST ",), (b" LIST",), (b"LIST x",), (b"LISTX",), (b"LIST\tx",),
       (b"GET",), (b"GET ",), (b"GET  P01",), (b"GET P01 x",), (b"GET P01 ",), (b" GET P01",), (b"get P01",),
       (b"QUIT ",), (b"quit",), (b"HELLO",), (b"QUITE",), title="Dòng {0!r}: 400 BAD_REQUEST")
def test_bad_lines(ctx, line):
    c = ctx.connect()
    roundtrip(c, line)
    roundtrip(c, b"LIST")   # vẫn dùng tiếp được


@group("basic")
def test_quit_closes(ctx):
    """QUIT: BYE rồi đóng; byte đứng sau QUIT bị bỏ qua và không lọt sang client sau"""
    c = ctx.connect()
    c.send(b"QUIT\nLIST\n")
    c.expect_bytes(b"BYE\n")
    c.expect_closed(timeout=1.5)
    d = ctx.connect(name="sau")
    roundtrip(d, b"GET P01")


# ---------------- edge ----------------

@group("edge")
def test_crlf(ctx):
    """'\\r\\n' cuối dòng: bỏ MỘT '\\r'; '\\r\\r\\n' thì còn một '\\r' nên là lệnh sai"""
    c = ctx.connect()
    c.send(b"LIST\r\n")
    c.expect_bytes(BLOCK)
    c.send(b"GET P01\r\n")
    c.expect_bytes(b"200 OK P01|Mouse|100000|10\n")
    c.send(b"\r\n")
    c.expect_bytes(b"400 BAD_REQUEST\n")
    c.send(b"LIST\r\r\n")
    c.expect_bytes(b"400 BAD_REQUEST\n")


@group("edge")
def test_long_line_1000(ctx):
    """Dòng dài 1000 byte: 400, và lệnh sau vẫn đúng"""
    c = ctx.connect()
    roundtrip(c, b"A" * 1000)
    roundtrip(c, b"GET " + b"9" * 990)
    roundtrip(c, b"LIST")


@group("edge")
def test_many_blank_lines(ctx):
    """30 dòng trống liên tiếp, mỗi dòng một phản hồi 400"""
    c = ctx.connect()
    c.send(b"\n" * 30)
    c.expect_bytes(b"400 BAD_REQUEST\n" * 30)


@group("edge")
def test_high_bytes(ctx):
    """Byte >= 0x80 trong dòng: 400, không hỏng bộ đệm"""
    c = ctx.connect()
    roundtrip(c, bytes(range(0x80, 0x100)))
    roundtrip(c, b"LIST")


@group("edge")
def test_connect_close_no_data(ctx):
    """Ba client kết nối rồi đóng ngay không gửi gì; client sau vẫn được phục vụ"""
    for _ in range(3):
        ctx.connect().close()
    time.sleep(0.1)
    roundtrip(ctx.connect(name="sau"), b"LIST")


# ---------------- stream ----------------

@group("stream")
def test_byte_by_byte(ctx):
    """Ba lệnh gửi từng byte một"""
    c = ctx.connect()
    c.send_slowly(b"LIST\nGET P02\nBAD\n", chunk=1, delay=0.004)
    c.expect_bytes(BLOCK + expected(b"GET P02") + expected(b"BAD"), timeout=2)


@group("stream")
def test_command_split_in_two(ctx):
    """'LI' rồi (nghỉ 0.2s) 'ST\\n': phần dở phải được giữ lại để ghép với phần sau"""
    c = ctx.connect()
    c.send(b"LI")
    time.sleep(0.2)
    c.send(b"ST\n")
    c.expect_bytes(BLOCK)


@group("stream")
def test_newline_alone(ctx):
    """'GET P01' đến trước, '\\n' đến sau một mình"""
    c = ctx.connect()
    c.send(b"GET P01")
    time.sleep(0.15)
    c.expect_silence(0.05)
    c.send(b"\n")
    c.expect_bytes(expected(b"GET P01"))


@group("stream")
def test_crlf_split(ctx):
    """'\\r' và '\\n' đến ở hai lần gửi khác nhau"""
    c = ctx.connect()
    c.send(b"GET P03\r")
    time.sleep(0.15)
    c.send(b"\n")
    c.expect_bytes(expected(b"GET P03"))


@group("stream")
def test_burst_100_mixed(ctx):
    """100 lệnh dính nhau trong một lần gửi, trả lời đủ và đúng thứ tự"""
    c = ctx.connect()
    cmds = rand_commands(ctx.rng, 100)
    want, _ = model(cmds)
    c.send(b"".join(x + b"\n" for x in cmds))
    c.expect_bytes(want, timeout=3)


@group("stream")
def test_stale_data_after_long_line(ctx):
    """Lệnh dài rồi lệnh ngắn, mỗi lệnh một lượt gửi-nhận: dữ liệu cũ còn sót trong bộ đệm không được bị đọc lại"""
    c = ctx.connect()
    for raw in [b"GET P03", b"LIST", b"x", b"GET P02", b"HI", b"LIST", b"A" * 200, b"GET P01", b"", b"LIST"]:
        roundtrip(c, raw)


@group("stream")
@timeout(10)
def test_random_fragments(ctx):
    """300 lệnh ngẫu nhiên cắt thành mảnh 1–9 byte, so với mô hình"""
    c = ctx.connect()
    cmds = rand_commands(ctx.rng, 300)
    want, _ = model(cmds)
    c.send_chunks(b"".join(x + b"\n" for x in cmds), ctx.rng, 1, 9, delay=0.0005)
    c.expect_bytes(want, timeout=6)


# ---------------- robust ----------------

@group("robust")
def test_partial_line_then_close(ctx):
    """Client gửi dở 'LIS' (chưa có '\\n') rồi đóng: server không được chết, client sau vẫn được phục vụ"""
    a = ctx.connect(name="A")
    a.send(b"LIS")
    time.sleep(0.15)
    a.close()
    time.sleep(0.15)
    roundtrip(ctx.connect(name="B"), b"LIST")


@group("robust")
def test_partial_line_then_half_close(ctx):
    """Gửi dở rồi shutdown chiều gửi: dòng dở bị bỏ, không trả lời gì, server đóng kết nối"""
    a = ctx.connect(name="A")
    a.send(b"LIST")
    a.shutdown_write()
    a.expect_closed(timeout=1.5)
    roundtrip(ctx.connect(name="B"), b"GET P01")


@group("robust")
def test_leftover_not_leaked_to_next_client(ctx):
    """A gửi dở 'LIS' rồi đóng; B gửi 'T\\n': phải là lệnh 'T' (400), không được ghép thành LIST"""
    a = ctx.connect(name="A")
    a.send(b"LIS")
    time.sleep(0.15)
    a.close()
    time.sleep(0.15)
    b = ctx.connect(name="B")
    b.send(b"T\n")
    b.expect_bytes(b"400 BAD_REQUEST\n")


@group("robust")
def test_reset_mid_line(ctx):
    """Client đọc xong phản hồi, gửi dở một lệnh rồi bị RST: server đóng client đó, phục vụ tiếp client sau"""
    a = ctx.connect(name="A")
    roundtrip(a, b"LIST")
    a.send(b"GET P0")
    time.sleep(0.1)
    a.reset()
    time.sleep(0.15)
    roundtrip(ctx.connect(name="B"), b"LIST")


@group("robust")
def test_binary_garbage_lines(ctx):
    """60 dòng byte ngẫu nhiên (không 0x00, không '\\n'): mọi dòng 400, so với mô hình"""
    c = ctx.connect()
    lines = []
    for _ in range(60):
        n = ctx.rng.randint(1, 120)
        lines.append(bytes(ctx.rng.choice([b for b in range(1, 256) if b != 10]) for _ in range(n)))
    want, _ = model(lines)
    c.send(b"".join(x + b"\n" for x in lines))
    c.expect_bytes(want, timeout=3)


# ---------------- stress ----------------

@group("stress")
@timeout(15)
def test_fd_leak_300(ctx):
    """300 lượt kết nối-ngắt liên tiếp (bài nộp chỉ có 256 file descriptor: quên close() là hết)"""
    for i in range(300):
        c = ctx.connect(name=f"c{i}")
        roundtrip(c, b"GET P01")
        c.close()
    roundtrip(ctx.connect(name="cuoi"), b"LIST")


@group("stress")
@timeout(20)
def test_random_2000_vs_model(ctx):
    """2000 lệnh ngẫu nhiên gửi theo lô 1–50 lệnh, so với mô hình"""
    c = ctx.connect()
    cmds = [x for x in rand_commands(ctx.rng, 2000) if x != b"QUIT"]
    i = 0
    while i < len(cmds):
        n = ctx.rng.randint(1, 50)
        batch = cmds[i:i + n]
        i += n
        want, _ = model(batch)
        c.send(b"".join(x + b"\n" for x in batch))
        c.expect_bytes(want, timeout=3)


@group("stress")
@timeout(15)
def test_1000_lists_pipelined(ctx):
    """1000 lệnh LIST gửi dồn một lần (80 KB phản hồi)"""
    c = ctx.connect()
    c.send(b"LIST\n" * 1000)
    c.expect_bytes(BLOCK * 1000, timeout=8)
