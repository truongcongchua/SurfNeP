# Thiết kế: docs/TEST-DESIGN.md
import time

from njlib import WA, Fail, cases, group, sample, timeout


def up(line):
    return bytes(b - 32 if 97 <= b <= 122 else b for b in line)


def model(lines):
    """Phản hồi mong đợi cho danh sách dòng (bytes, không gồm \\n), dừng ở QUIT."""
    out = b""
    k = 0
    for ln in lines:
        raw = ln[:-1] if ln.endswith(b"\r") else ln
        if raw == b"QUIT":
            return out + b"BYE\n", True
        k += 1
        out += b"%d " % k + up(raw) + b"\n"
    return out, False


def rand_lines(rng, n, maxlen=60):
    alpha = b"abcxyzABC019 .,;:!?|-_\xc3\xa1\xff\r"
    res = []
    for _ in range(n):
        ln = bytes(rng.choice(alpha) for _ in range(rng.randint(0, maxlen)))
        if ln.rstrip(b"\r") == b"QUIT":
            ln = b"quit"
        res.append(ln)
    return res


@sample
def test_example(ctx):
    """Ví dụ trong đề: hello world, 'Ab1\\r\\n', dòng trống, rồi QUIT"""
    c = ctx.connect()
    c.send(b"hello world\n")
    c.expect_bytes(b"1 HELLO WORLD\n")
    c.send(b"Ab1\r\n")
    c.expect_bytes(b"2 AB1\n")
    c.send(b"\n")
    c.expect_bytes(b"3 \n")
    c.send(b"QUIT\n")
    c.expect_bytes(b"BYE\n")
    c.expect_closed(timeout=1.5)


@sample
def test_two_clients_counter_restarts(ctx):
    """Kết nối mới đếm lại từ 1"""
    a = ctx.connect(name="A")
    a.send(b"x\ny\n")
    a.expect_bytes(b"1 X\n2 Y\n")
    a.send(b"QUIT\n")
    a.expect_bytes(b"BYE\n")
    a.expect_closed(timeout=1.5)
    b = ctx.connect(name="B")
    b.send(b"z\n")
    b.expect_bytes(b"1 Z\n")


# ---------------- basic ----------------

@group("basic")
def test_uppercase_only_letters(ctx):
    """Chỉ a-z đổi thành A-Z; chữ số, dấu câu, '@' '[' '`' '{' (ngay ngoài dải) và byte >= 0x80 giữ nguyên"""
    c = ctx.connect()
    line = b"az@[`{~ 09 AZ \xc3\xa1\xff\x80"
    c.send(line + b"\n")
    c.expect_bytes(b"1 " + up(line) + b"\n")


@group("basic")
def test_quit_is_case_sensitive(ctx):
    """quit, QUIT_, QUIT x, ' QUIT' chỉ là dòng thường"""
    c = ctx.connect()
    lines = [b"quit", b"Quit", b"QUIT ", b" QUIT", b"QUITx", b"QUIT x"]
    c.send(b"".join(x + b"\n" for x in lines))
    want, _ = model(lines)
    c.expect_bytes(want)
    c.send(b"QUIT\n")
    c.expect_bytes(b"BYE\n")


@group("basic")
def test_blank_lines(ctx):
    """Dòng trống (\\n và \\r\\n) vẫn được đánh số và trả '<k> '"""
    c = ctx.connect()
    c.send(b"\n\r\n\n")
    c.expect_bytes(b"1 \n2 \n3 \n")


@group("basic")
def test_many_on_one_connection(ctx):
    """60 dòng hỏi-đáp liên tiếp, số thứ tự tăng đều"""
    c = ctx.connect()
    for i in range(1, 61):
        c.send(f"dong so {i}\n".encode())
        c.expect_bytes(f"{i} DONG SO {i}\n".encode())


@group("basic")
def test_quit_before_any_line(ctx):
    """QUIT ngay khi vừa kết nối"""
    c = ctx.connect()
    c.send(b"QUIT\n")
    c.expect_bytes(b"BYE\n")
    c.expect_closed(timeout=1.5)


@group("basic")
def test_quit_crlf(ctx):
    """QUIT\\r\\n cũng là QUIT"""
    c = ctx.connect()
    c.send(b"a\nQUIT\r\n")
    c.expect_bytes(b"1 A\nBYE\n")
    c.expect_closed(timeout=1.5)


# ---------------- edge ----------------

@group("edge")
@cases(1, 2, 999, 1000, title="Dòng dài {0} byte")
def test_line_length(ctx, n):
    c = ctx.connect()
    ln = (b"aB1" * 400)[:n]
    c.send(ln + b"\n")
    c.expect_bytes(b"1 " + up(ln) + b"\n")
    c.send(ln + b"\r\n")
    c.expect_bytes(b"2 " + up(ln) + b"\n")


@group("edge")
def test_cr_only_one_stripped(ctx):
    """Chỉ bỏ MỘT '\\r' cuối dòng: 'a\\r\\r\\n' giữ lại một '\\r'; '\\r' ở giữa dòng giữ nguyên"""
    c = ctx.connect()
    c.send(b"a\r\r\nb\rc\n")
    c.expect_bytes(b"1 A\r\n2 B\rC\n")


@group("edge")
def test_lone_cr_line(ctx):
    """Dòng chỉ gồm '\\r\\n' là dòng trống, '\\r\\r\\n' là dòng chứa một '\\r'"""
    c = ctx.connect()
    c.send(b"\r\n\r\r\n")
    c.expect_bytes(b"1 \n2 \r\n")


@group("edge")
def test_bytes_after_quit_ignored(ctx):
    """Byte dính sau QUIT (cả dòng hoàn chỉnh) bị bỏ qua và không lọt sang client sau"""
    a = ctx.connect(name="A")
    a.send(b"mot\nQUIT\nhai\nba\n")
    a.expect_bytes(b"1 MOT\nBYE\n")
    a.expect_closed(timeout=1.5)
    b = ctx.connect(name="B")
    b.send(b"x\n")
    b.expect_bytes(b"1 X\n")


# ---------------- stream ----------------

@group("stream")
def test_byte_by_byte(ctx):
    """Từng byte một, kể cả '\\r' và '\\n' ở hai lần gửi khác nhau"""
    c = ctx.connect()
    c.send_slowly(b"hello\r\nworld\r\nQUIT\r\n", chunk=1, delay=0.01)
    c.expect_bytes(b"1 HELLO\n2 WORLD\nBYE\n")
    c.expect_closed(timeout=1.5)


@group("stream")
def test_split_inside_line(ctx):
    """Dòng bị cắt đôi, nửa sau đến sau 0.1 giây; server không được trả lời sớm"""
    c = ctx.connect()
    c.send(b"nua dau ")
    c.expect_silence(0.15)
    c.send(b"nua sau\n")
    c.expect_bytes(b"1 NUA DAU NUA SAU\n")


@group("stream")
def test_split_crlf(ctx):
    """'\\r' đến trước, '\\n' đến sau: vẫn là một dòng, không có '\\r' trong câu trả lời"""
    c = ctx.connect()
    c.send(b"abc\r")
    c.expect_silence(0.15)
    c.send(b"\n")
    c.expect_bytes(b"1 ABC\n")


@group("stream")
def test_coalesced(ctx):
    """Năm dòng dính nhau trong một lần gửi (kết thúc bằng QUIT)"""
    c = ctx.connect()
    c.send(b"mot\nhai\n\nbon\nQUIT\n")
    c.expect_bytes(b"1 MOT\n2 HAI\n3 \n4 BON\nBYE\n")


@group("stream")
def test_last_line_partial_in_same_send(ctx):
    """Lần gửi 1 gồm 2 dòng + nửa dòng thứ 3; lần gửi 2 là phần còn lại: trả đủ 3 dòng, không mất nửa dòng"""
    c = ctx.connect()
    c.send(b"mot\nhai\nba ba")
    c.expect_bytes(b"1 MOT\n2 HAI\n")
    time.sleep(0.05)
    c.send(b" ba\n")
    c.expect_bytes(b"3 BA BA BA\n")


@group("stream")
def test_random_fragments(ctx):
    """300 dòng ngẫu nhiên cắt thành mảnh 1-9 byte, so với mô hình"""
    rng = ctx.rng
    lines = rand_lines(rng, 300)
    want, _ = model(lines)
    c = ctx.connect()
    c.send_chunks(b"".join(x + b"\n" for x in lines), rng, 1, 9, delay=0)
    c.expect_bytes(want, timeout=3)


@group("stream")
def test_buffer_boundaries(ctx):
    """Dòng dài 1000 byte gửi liên tiếp sao cho ranh giới các lần recv rơi vào nhiều vị trí khác nhau"""
    c = ctx.connect()
    rng = ctx.rng
    lines = [bytes(rng.choice(b"abcXYZ019") for _ in range(1000)) for _ in range(12)]
    want, _ = model(lines)
    c.send_chunks(b"".join(x + b"\n" for x in lines), rng, 500, 1700, delay=0.002)
    c.expect_bytes(want, timeout=3)


# ---------------- robust ----------------

@group("robust")
def test_partial_line_then_close_not_answered(ctx):
    """Client gửi 'abc' (chưa có \\n) rồi đóng: không trả lời; client sau bắt đầu từ k = 1 và không thấy 'abc'"""
    a = ctx.connect(name="A")
    a.send(b"hoan chinh\nabc")
    a.expect_bytes(b"1 HOAN CHINH\n")
    a.shutdown_write()
    a.expect_closed(timeout=1.5)
    b = ctx.connect(name="B")
    b.send(b"d\n")
    b.expect_bytes(b"1 D\n")


@group("robust")
def test_leftover_does_not_leak_to_next_client(ctx):
    """Client A gửi dở 'xyz' rồi reset; client B gửi 'ok\\n' phải nhận '1 OK', không phải '1 XYZOK'"""
    a = ctx.connect(name="A")
    a.send(b"xyz")
    time.sleep(0.1)
    a.reset()
    b = ctx.connect(name="B")
    b.send(b"ok\n")
    b.expect_bytes(b"1 OK\n")


@group("robust")
def test_half_close_after_lines(ctx):
    """Gửi 5 dòng rồi shutdown(SHUT_WR): nhận đủ 5 câu trả lời rồi server đóng"""
    c = ctx.connect()
    c.send(b"a\nb\nc\nd\ne\n")
    c.shutdown_write()
    got = c.recv_all_until_close(timeout=2)
    if got != b"1 A\n2 B\n3 C\n4 D\n5 E\n":
        raise Fail(WA, f"nhận {got!r}")


@group("robust")
def test_connect_and_close_silently(ctx):
    """Kết nối rồi đóng ngay không gửi gì, 5 lần; sau đó vẫn phục vụ bình thường"""
    for i in range(5):
        c = ctx.connect(name=f"S{i}")
        c.close()
    c = ctx.connect(name="that")
    c.send(b"van song\n")
    c.expect_bytes(b"1 VAN SONG\n")


@group("robust")
def test_reset_after_replies(ctx):
    """Client reset sau khi đã đọc hết phản hồi: server phục vụ tiếp client kế"""
    a = ctx.connect(name="A")
    a.send(b"x\n")
    a.expect_bytes(b"1 X\n")
    a.reset()
    b = ctx.connect(name="B")
    b.send(b"y\n")
    b.expect_bytes(b"1 Y\n")


# ---------------- stress ----------------

@group("stress")
@timeout(15)
def test_1000_pipelined(ctx):
    """1000 dòng ngẫu nhiên dồn trong một lần gửi, so với mô hình"""
    rng = ctx.rng
    lines = rand_lines(rng, 1000, 40)
    want, _ = model(lines)
    c = ctx.connect()
    c.send(b"".join(x + b"\n" for x in lines))
    c.expect_bytes(want, timeout=4)


@group("stress")
@timeout(20)
def test_random_vs_model(ctx):
    """20 client lần lượt, mỗi client gửi 1-50 dòng ngẫu nhiên (có thể có QUIT) cắt mảnh ngẫu nhiên"""
    rng = ctx.rng
    for i in range(20):
        lines = rand_lines(rng, rng.randint(1, 50), 30)
        if rng.random() < 0.5:
            lines.insert(rng.randint(0, len(lines)), b"QUIT" + (b"\r" if rng.random() < 0.3 else b""))
        want, quit_ = model(lines)
        for j, ln in enumerate(lines):  # không gửi gì sau QUIT: server đóng khi còn dữ liệu chưa đọc sẽ gây RST, mất BYE
            if (ln[:-1] if ln.endswith(b"\r") else ln) == b"QUIT":
                lines = lines[:j + 1]
                break
        c = ctx.connect(name=f"C{i}")
        c.send_chunks(b"".join(x + b"\n" for x in lines), rng, 1, 15, delay=0)
        c.expect_bytes(want, timeout=3)
        if quit_:
            c.expect_closed(timeout=1.5)
        c.close()
        ctx.close_quietly(c)


@group("stress")
@timeout(20)
def test_fd_leak_300(ctx):
    """300 client lần lượt (giới hạn 256 file descriptor), mỗi client đếm lại từ 1"""
    for i in range(300):
        c = ctx.connect(name=f"C{i}")
        c.send(b"p\n")
        c.expect_bytes(b"1 P\n")
        c.close()
        ctx.close_quietly(c)
    c = ctx.connect(name="cuoi")
    c.send(b"cuoi\nQUIT\n")
    c.expect_bytes(b"1 CUOI\nBYE\n")
