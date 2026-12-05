# Thiết kế: docs/TEST-DESIGN.md. Bộ chấm đóng vai server, client của bài nộp in phản hồi ra stdout.
import socket
import time

from njlib import WA, Fail, cases, group, sample, timeout

HIST = ["200 OK 2", "5000 100 2026-12-01", "7000 250 2026-12-02"]


def start(ctx):
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port)
    conn = srv.accept()
    conn.expect_bytes(b"HISTORY\n", timeout=1.5)  # đúng 8 byte, không có CR
    return cli, conn


def text(lines):
    return "".join(x + "\n" for x in lines)


def finish(ctx, cli, want_lines):
    """Client phải thoát mã 0 và stdout đúng bằng want_lines."""
    code = cli.wait(timeout=2.0)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0, nhận được {code}")
    out = cli.stdout()
    if out != text(want_lines):
        raise Fail(WA, f"stdout mong đợi {text(want_lines)!r:.300}, nhận được {out!r:.300}")


def block(k, prefix="d"):
    return [f"200 OK {k}"] + [f"{prefix}{i}|{i * 7}|x" for i in range(k)]


@sample
def test_example(ctx):
    """Phản hồi thành công đếm trước 2 dòng: in 3 dòng rồi thoát (server chưa đóng kết nối)"""
    cli, conn = start(ctx)
    conn.send(text(HIST))
    finish(ctx, cli, HIST)


@sample
def test_error_line_only(ctx):
    """Dòng đầu là lỗi: in đúng dòng đó rồi thoát, không chờ thêm"""
    cli, conn = start(ctx)
    conn.send("401 NOT_LOGGED_IN\n")
    finish(ctx, cli, ["401 NOT_LOGGED_IN"])


@group("basic")
def test_sends_only_history(ctx):
    """Client gửi đúng 'HISTORY\\n' và không gửi gì thêm trong lúc chờ và sau khi nhận xong"""
    cli, conn = start(ctx)
    conn.expect_silence(0.3)
    conn.send(text(HIST))
    finish(ctx, cli, HIST)
    conn.expect_closed(timeout=1.0)


@group("basic")
@cases(1, 3, 10, 99, 100, title="k = {0}")
def test_counts(ctx, k):
    cli, conn = start(ctx)
    lines = block(k)
    conn.send(text(lines))
    finish(ctx, cli, lines)


@group("basic")
@cases(("400 BAD_REQUEST",), ("401 NOT_LOGGED_IN",), ("403 DENIED",), ("503 SERVER_BUSY",), ("999 X",),
       title="Dòng đầu {0!r}: chỉ in dòng đó")
def test_non_200_first_line(ctx, first):
    cli, conn = start(ctx)
    conn.send(first + "\n")
    finish(ctx, cli, [first])


@group("edge")
def test_zero_count(ctx):
    """k = 0: in đúng dòng '200 OK 0' rồi thoát ngay (không chờ dòng nào)"""
    cli, conn = start(ctx)
    conn.send("200 OK 0\n")
    finish(ctx, cli, ["200 OK 0"])


@group("edge")
@cases("200 OK", "200 OK ", "200 OK abc", "200 OK 3 x", "200 OK -1", "200 OK 12345", "200 OK 0x3", "2000 OK 3",
       "200  OK 3", "200 ok 3", "200 OK3", title="Dòng đầu {0!r} không đúng dạng '200 OK <k>': là cả phản hồi")
def test_not_a_count(ctx, first):
    cli, conn = start(ctx)
    conn.send(first + "\nkhong in 1\nkhong in 2\nkhong in 3\n")
    finish(ctx, cli, [first])


@group("edge")
def test_extra_lines_not_printed(ctx):
    """Server gửi thừa dòng sau dòng thứ k: không in dòng thừa"""
    cli, conn = start(ctx)
    conn.send(text(block(3)) + "thua 1\nthua 2\n200 OK 1\nx\n")
    finish(ctx, cli, block(3))


@group("edge")
def test_data_lines_look_like_header(ctx):
    """Dòng dữ liệu giống hệt dòng đầu hay END vẫn chỉ là dữ liệu và được tính vào k"""
    cli, conn = start(ctx)
    lines = ["200 OK 5", "200 OK 3", "END", "401 NOT_LOGGED_IN", "200 OK", "200 OK 0"]
    conn.send(text(lines + ["khong in"]))
    finish(ctx, cli, lines)


@group("edge")
def test_blank_data_lines(ctx):
    """Dòng dữ liệu rỗng cũng là một dòng: '200 OK 3' + 3 dòng rỗng"""
    cli, conn = start(ctx)
    conn.send("200 OK 3\n\n\n\nkhong in\n")
    finish(ctx, cli, ["200 OK 3", "", "", ""])


@group("edge")
def test_long_lines(ctx):
    """Dòng dữ liệu dài 1000 byte"""
    cli, conn = start(ctx)
    lines = ["200 OK 3", "A" * 999, "B" * 1000, "C|" + "d" * 500]
    conn.send(text(lines))
    finish(ctx, cli, lines)


@group("stream")
def test_byte_by_byte(ctx):
    """Cả phản hồi gửi từng byte một"""
    cli, conn = start(ctx)
    conn.send_slowly(text(HIST), chunk=1, delay=0.003)
    finish(ctx, cli, HIST)


@group("stream")
def test_count_split_across_sends(ctx):
    """'200 OK 1' đến trước, '2\\n' đến sau: k = 12, không phải 1"""
    cli, conn = start(ctx)
    lines = block(12)
    conn.send("200 OK 1")
    time.sleep(0.15)
    conn.send("2\n" + text(lines[1:]))
    finish(ctx, cli, lines)


@group("stream")
def test_first_line_then_wait(ctx):
    """Dòng đầu đến trước, dữ liệu đến sau mỗi 0.2 giây: client không được thoát sớm"""
    cli, conn = start(ctx)
    conn.send("200 OK 2\n")
    time.sleep(0.2)
    conn.send("a|1\n")
    time.sleep(0.2)
    conn.send("b|2\n")
    finish(ctx, cli, ["200 OK 2", "a|1", "b|2"])


@group("stream")
@timeout(10)
def test_random_chunks(ctx):
    """Phản hồi 41 dòng cắt thành mảnh ngẫu nhiên 1-7 byte"""
    cli, conn = start(ctx)
    lines = block(40)
    conn.send_chunks(text(lines), ctx.rng, 1, 7, delay=0.001)
    finish(ctx, cli, lines)


@group("stream")
def test_error_then_pipelined_junk(ctx):
    """Dòng lỗi và dữ liệu thừa đến trong một lần gửi: chỉ in dòng lỗi"""
    cli, conn = start(ctx)
    conn.send("404 NOT_FOUND\n200 OK 1\nx\n")
    finish(ctx, cli, ["404 NOT_FOUND"])


@group("robust")
def test_server_closes_mid_block(ctx):
    """Server đóng kết nối khi mới gửi 2/5 dòng: in những dòng đã có, thoát mã 0"""
    cli, conn = start(ctx)
    conn.send("200 OK 5\na|1\nb|2\nc|")
    time.sleep(0.1)
    conn.close()
    finish(ctx, cli, ["200 OK 5", "a|1", "b|2"])


@group("robust")
def test_server_closes_without_reply(ctx):
    """Server đóng ngay không trả lời: không in gì, thoát mã 0"""
    cli, conn = start(ctx)
    conn.close()
    finish(ctx, cli, [])


@group("robust")
def test_server_reset_mid_block(ctx):
    """Server reset (RST) giữa chừng: thoát mã 0, không treo"""
    cli, conn = start(ctx)
    conn.send("200 OK 4\na|1\n")
    time.sleep(0.1)
    conn.reset()
    code = cli.wait(timeout=2.0)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0 khi bị reset, nhận được {code}")
    if cli.stdout() != "200 OK 4\na|1\n":
        raise Fail(WA, f"stdout mong đợi hai dòng đã nhận, nhận được {cli.stdout()!r}")


@group("edge")
def test_connection_refused(ctx):
    """Server không mở cổng: báo lỗi, thoát mã khác 0"""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    cli = ctx.run_client("127.0.0.1", port)
    code = cli.wait(timeout=3)
    if code <= 0:
        raise Fail(WA, f"không kết nối được mà client thoát mã {code}: phải thoát mã dương khác 0")


@group("stress")
@timeout(12)
def test_big_block(ctx):
    """k = 3000 (~100 KB) gửi dồn một lần"""
    cli, conn = start(ctx)
    lines = ["200 OK 3000"] + [f"P{i:05d}|Item number {i}|{i * 100}|{i % 100}" for i in range(3000)]
    conn.send(text(lines))
    finish(ctx, cli, lines)


@group("stress")
@timeout(15)
def test_big_block_chunks(ctx):
    """k = 3000 cắt mảnh ngẫu nhiên 1-400 byte"""
    cli, conn = start(ctx)
    lines = ["200 OK 3000"] + [f"P{i:05d}|Item number {i}|{i * 100}|{i % 100}" for i in range(3000)]
    conn.send_chunks(text(lines), ctx.rng, 1, 400, delay=0)
    finish(ctx, cli, lines)
