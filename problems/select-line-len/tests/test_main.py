import time

from njlib import WA, Fail, cases, group, sample, timeout

SETTLE = 0.15


def lens(ctx, c, line, want, t=1.5):
    c.send(line)
    c.expect_line(f"LEN {want}", timeout=t)


@sample
def test_one_line(ctx):
    """Một dòng hoàn chỉnh: hello → LEN 5"""
    a = ctx.connect(name="A")
    lens(ctx, a, b"hello\n", 5)


@sample
def test_two_lines_in_order(ctx):
    """Hai dòng gửi riêng: hai câu trả lời đúng thứ tự"""
    a = ctx.connect(name="A")
    lens(ctx, a, b"abc\n", 3)
    lens(ctx, a, b"de\n", 2)


@group("basic")
def test_no_greeting(ctx):
    """Server không chào khi kết nối và im lặng khi chưa đủ dòng"""
    a = ctx.connect(name="A")
    a.expect_silence(0.3)
    a.send(b"abc")
    a.expect_silence(0.3)


@group("basic")
def test_empty_line(ctx):
    """Dòng trống \\n → LEN 0"""
    a = ctx.connect(name="A")
    lens(ctx, a, b"\n", 0)


@group("basic")
def test_crlf(ctx):
    """\\r\\n: không tính \\r; dòng chỉ có \\r\\n cho LEN 0"""
    a = ctx.connect(name="A")
    lens(ctx, a, b"hello\r\n", 5)
    lens(ctx, a, b"\r\n", 0)


@group("basic")
def test_only_one_cr_removed(ctx):
    """Chỉ bỏ MỘT \\r cuối dòng: 'a\\r\\r\\n' → LEN 2; \\r giữa dòng vẫn tính"""
    a = ctx.connect(name="A")
    lens(ctx, a, b"a\r\r\n", 2)
    lens(ctx, a, b"a\rb\n", 3)


@group("basic")
def test_spaces_counted(ctx):
    """Dấu cách ở đầu, giữa, cuối dòng đều được tính"""
    a = ctx.connect(name="A")
    lens(ctx, a, b"  a  b  \n", 8)


@group("basic")
def test_two_clients_independent(ctx):
    """Hai client gửi riêng, mỗi người nhận câu trả lời của mình"""
    a = ctx.connect(name="A")
    b = ctx.connect(name="B")
    a.send(b"12345\n")
    b.send(b"xy\n")
    a.expect_line("LEN 5")
    b.expect_line("LEN 2")
    a.expect_silence(0.2)
    b.expect_silence(0.1)


@group("stream")
def test_split_in_two(ctx):
    """Một dòng chia làm hai lần gửi: chỉ trả lời sau khi có \\n"""
    a = ctx.connect(name="A")
    a.send(b"hel")
    a.expect_silence(0.25)
    a.send(b"lo\n")
    a.expect_line("LEN 5")


@group("stream")
def test_byte_by_byte(ctx):
    """Gửi từng byte một (kể cả \\r và \\n rời nhau): một câu trả lời duy nhất"""
    a = ctx.connect(name="A")
    a.send_slowly(b"hello world\r\n", chunk=1, delay=0.01)
    a.expect_line("LEN 11")
    a.expect_silence(0.2)


@group("stream")
def test_cr_and_lf_in_separate_sends(ctx):
    """\\r đến trước, \\n đến sau: vẫn là LEN không tính \\r"""
    a = ctx.connect(name="A")
    a.send(b"abc\r")
    a.expect_silence(0.2)
    a.send(b"\n")
    a.expect_line("LEN 3")


@group("stream")
@cases((1,), (2,), (3,), (7,), title="Dòng 20 byte gửi từng mảnh {0} byte")
def test_chunk_sizes(ctx, chunk):
    a = ctx.connect(name="A")
    a.send_slowly(b"x" * 20 + b"\n", chunk=chunk, delay=0.005)
    a.expect_line("LEN 20")


@group("stream")
def test_three_lines_glued(ctx):
    """Ba dòng dính nhau trong một lần gửi: ba câu trả lời đúng thứ tự"""
    a = ctx.connect(name="A")
    a.send(b"a\nbb\nccc\n")
    a.expect_lines(["LEN 1", "LEN 2", "LEN 3"])


@group("stream")
def test_glued_with_tail(ctx):
    """Hai dòng + nửa dòng dính nhau: trả lời 2 dòng, nửa dòng chờ phần còn lại"""
    a = ctx.connect(name="A")
    a.send(b"ab\ncd\nefg")
    a.expect_lines(["LEN 2", "LEN 2"])
    a.expect_silence(0.25)
    a.send(b"h\n")
    a.expect_line("LEN 4")


@group("stream")
def test_tail_then_head(ctx):
    """Phần cuối của dòng trước + đầu của dòng sau trong cùng một lần gửi"""
    a = ctx.connect(name="A")
    a.send(b"abc")
    a.expect_silence(0.2)
    a.send(b"d\nxy")
    a.expect_line("LEN 4")
    a.expect_silence(0.2)
    a.send(b"z\n")
    a.expect_line("LEN 3")


@group("stream")
def test_many_lines_in_one_send(ctx):
    """200 dòng độ dài 0..199 gửi một lần: 200 câu trả lời đúng thứ tự"""
    a = ctx.connect(name="A")
    a.send(b"".join(b"q" * (i % 200) + b"\n" for i in range(200)))
    a.expect_lines([f"LEN {i % 200}" for i in range(200)], timeout=3.0)


@group("concurrency")
def test_two_clients_partial_interleaved(ctx):
    """A và B cùng gửi dở dang xen kẽ: mỗi người ghép đúng dòng của mình"""
    a = ctx.connect(name="A")
    b = ctx.connect(name="B")
    a.send(b"aaa")
    b.send(b"bbbbbb")
    a.expect_silence(0.15)
    a.send(b"aa\n")
    a.expect_line("LEN 5")
    b.expect_silence(0.15)
    b.send(b"b\n")
    b.expect_line("LEN 7")


@group("concurrency")
def test_partial_survives_other_traffic(ctx):
    """A gửi dở dang, B gửi và nhận nhiều dòng: phần dở của A vẫn nguyên"""
    a = ctx.connect(name="A")
    b = ctx.connect(name="B")
    a.send(b"hello")
    for i in range(1, 6):
        lens(ctx, b, b"x" * i + b"\n", i)
    a.send(b" world\n")
    a.expect_line("LEN 11")


@group("concurrency")
@timeout(20)
def test_random_chunks_many_clients(ctx):
    """8 client gửi dòng ngẫu nhiên, cắt mảnh ngẫu nhiên, xen kẽ nhau: so với mô hình"""
    rng = ctx.rng
    n = 8
    conns = [ctx.connect(name=f"c{i}") for i in range(n)]
    want = [[] for _ in range(n)]
    pending = [b"" for _ in range(n)]
    for i in range(n):
        for _ in range(25):
            ln = rng.randrange(0, 60)
            eol = b"\r\n" if rng.random() < 0.3 else b"\n"
            pending[i] += bytes(rng.choice(b"abcxyz 019") for _ in range(ln)) + eol
            want[i].append(ln)
    while any(pending):
        i = rng.randrange(n)
        if not pending[i]:
            continue
        k = rng.randrange(1, 9)
        conns[i].send(pending[i][:k])
        pending[i] = pending[i][k:]
        time.sleep(0.001)
    for i in range(n):
        conns[i].expect_lines([f"LEN {x}" for x in want[i]], timeout=3.0)


@group("edge")
def test_longest_line(ctx):
    """Dòng 1000 byte (gửi từng khúc 100 byte): LEN 1000"""
    a = ctx.connect(name="A")
    a.send_slowly(b"k" * 1000 + b"\n", chunk=100, delay=0.005)
    a.expect_line("LEN 1000")


@group("edge")
def test_binary_bytes_counted(ctx):
    """Byte lạ (0xFF, 0x01, \\t) cũng được tính 1 byte mỗi cái"""
    a = ctx.connect(name="A")
    lens(ctx, a, b"\xff\x01\tz\n", 4)


@group("edge")
def test_unfinished_line_dropped_on_close(ctx):
    """Client gửi dở rồi đóng: không trả lời; client sau không bị dính phần dở đó"""
    a = ctx.connect(name="A")
    a.send(b"dangdo")
    a.shutdown_write()
    a.expect_closed(timeout=1.0)
    time.sleep(SETTLE)
    b = ctx.connect(name="B")
    lens(ctx, b, b"ok\n", 2)


@group("edge")
def test_new_client_starts_with_empty_buffer(ctx):
    """Client cũ gửi dở rồi đóng; client mới (có thể trùng fd) bắt đầu với bộ đệm rỗng"""
    for i in range(4):
        a = ctx.connect(name=f"dong{i}")
        a.send(b"rac-chua-xong")
        a.close()
        time.sleep(SETTLE)
        b = ctx.connect(name=f"moi{i}")
        lens(ctx, b, b"abc\n", 3)
        b.close()
        time.sleep(SETTLE)


@group("edge")
def test_close_in_the_middle(ctx):
    """A đóng giữa lúc B còn dở dang: B không bị ảnh hưởng"""
    a = ctx.connect(name="A")
    b = ctx.connect(name="B")
    b.send(b"123")
    a.send(b"zz\n")
    a.expect_line("LEN 2")
    a.close()
    time.sleep(SETTLE)
    b.send(b"45\n")
    b.expect_line("LEN 5")


@group("robust")
def test_reset_clients(ctx):
    """5 client bị reset giữa chừng: server vẫn sống và phục vụ tiếp"""
    cs = [ctx.connect(name=f"r{i}") for i in range(5)]
    for c in cs:
        c.send(b"nua")
        c.reset()
    time.sleep(SETTLE * 2)
    ctx.expect_alive("sau 5 client reset")
    a = ctx.connect(name="A")
    lens(ctx, a, b"ok\n", 2)


@group("stress")
def test_50_clients_each_own_line(ctx):
    """50 client cùng lúc, mỗi người một dòng độ dài khác nhau, gửi dở dang rồi hoàn tất"""
    cs = [ctx.connect(name=f"c{i}") for i in range(50)]
    for i, c in enumerate(cs):
        c.send(b"p" * i)
    time.sleep(0.2)
    for i, c in enumerate(cs):
        c.send(b"q\n")
    for i, c in enumerate(cs):
        c.expect_line(f"LEN {i + 1}", timeout=2.0)


@group("stress")
@timeout(25)
def test_300_clients_fd_leak(ctx):
    """300 client lần lượt (chỉ có 256 fd): quên close() là hết fd"""
    for i in range(300):
        c = ctx.connect(name=f"c{i}")
        lens(ctx, c, b"ab\n", 2)
        ctx.close_quietly(c)
        time.sleep(0.02)
