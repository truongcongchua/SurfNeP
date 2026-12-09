# Thiết kế: docs/TEST-DESIGN.md. Bộ chấm đóng vai server, client của bài nộp in phản hồi ra stdout.
import socket
import time

from njlib import WA, Fail, cases, group, sample, timeout

OK = ["200 OK", "P01|Mouse|100000|10", "P02|Keyboard|200000|20", "P03|Monitor|2000000|5", "END"]


def start(ctx):
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port)
    conn = srv.accept()
    conn.expect_bytes(b"LIST\n", timeout=1.5)  # đúng 5 byte, không có CR
    return cli, conn


def text(lines):
    return "".join(x + "\n" for x in lines)


def finish(ctx, cli, want_lines, keep_open=None):
    """Client phải thoát mã 0 và stdout đúng bằng want_lines."""
    code = cli.wait(timeout=2.0)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0, nhận được {code}")
    out = cli.stdout()
    if out != text(want_lines):
        raise Fail(WA, f"stdout mong đợi {text(want_lines)!r:.300}, nhận được {out!r:.300}")


@sample
def test_example(ctx):
    """Phản hồi thành công: in đủ các dòng tới END, rồi thoát (server chưa đóng kết nối)"""
    cli, conn = start(ctx)
    conn.send(text(OK))
    finish(ctx, cli, OK)


@sample
def test_error_line_only(ctx):
    """Dòng đầu không phải 200: in đúng dòng đó rồi thoát, không chờ END"""
    cli, conn = start(ctx)
    conn.send("401 NOT_LOGGED_IN\n")
    finish(ctx, cli, ["401 NOT_LOGGED_IN"])


@group("basic")
def test_sends_only_list(ctx):
    """Client gửi đúng 'LIST\\n', và không gửi gì thêm trong lúc chờ phản hồi và sau khi nhận xong"""
    cli, conn = start(ctx)
    conn.expect_silence(0.3)
    conn.send(text(OK))
    finish(ctx, cli, OK)
    conn.expect_closed(timeout=1.0)


@group("basic")
def test_empty_block(ctx):
    """Phản hồi thành công không có dòng dữ liệu"""
    cli, conn = start(ctx)
    conn.send("200 OK\nEND\n")
    finish(ctx, cli, ["200 OK", "END"])


@group("basic")
@cases(("400 BAD_REQUEST",), ("401 NOT_LOGGED_IN",), ("409 INSUFFICIENT_STOCK",), ("503 SERVER_BUSY",), ("999 X",),
       ("500",), ("20 OK",), ("2 OK",), ("OK 200",), title="Dòng đầu {0!r}: chỉ in dòng đó")
def test_non_200_first_line(ctx, first):
    cli, conn = start(ctx)
    conn.send(first + "\n")
    finish(ctx, cli, [first])


@group("edge")
def test_no_output_after_end(ctx):
    """Sau END không in thêm gì dù server gửi tiếp (kể cả một dòng END nữa)"""
    cli, conn = start(ctx)
    conn.send(text(OK) + "200 OK 123\nEND\nlinh tinh\n")
    finish(ctx, cli, OK)


@group("edge")
def test_no_output_after_error(ctx):
    """Sau dòng lỗi không in thêm gì dù server gửi tiếp dòng khác"""
    cli, conn = start(ctx)
    conn.send("401 NOT_LOGGED_IN\nP01|Mouse|1|1\nEND\n")
    finish(ctx, cli, ["401 NOT_LOGGED_IN"])


@group("edge")
def test_end_lookalikes(ctx):
    """Chỉ dòng ĐÚNG BẰNG 'END' mới kết thúc; ENDING, END|, ' END', 'end', 'END ', 'XEND' là dữ liệu"""
    cli, conn = start(ctx)
    lines = ["200 OK", "ENDING|Mouse|1|1", "END|x|1|2", " END", "end", "END ", "XEND", "EN", "E", "ENDEND", "200 END",
             "END"]
    conn.send(text(lines + ["khong in"]))
    finish(ctx, cli, lines)


@group("edge")
def test_200_only_first_line(ctx):
    """Chữ 200 chỉ xét ở dòng đầu: dòng dữ liệu '401 ...' hay 'END' lẫn trong khối không làm đổi cách đọc"""
    cli, conn = start(ctx)
    lines = ["200 OK", "401 NOT_LOGGED_IN", "404 PRODUCT_NOT_FOUND", "x|y|1|1", "END"]
    conn.send(text(lines))
    finish(ctx, cli, lines)


@group("edge")
def test_long_lines(ctx):
    """Dòng dữ liệu dài 1000 byte"""
    cli, conn = start(ctx)
    lines = ["200 OK", "A" * 999, "B" * 1000, "C|" + "d" * 500, "END"]
    conn.send(text(lines))
    finish(ctx, cli, lines)


@group("stream")
def test_byte_by_byte(ctx):
    """Cả phản hồi gửi từng byte một"""
    cli, conn = start(ctx)
    conn.send_slowly(text(OK), chunk=1, delay=0.003)
    finish(ctx, cli, OK)


@group("stream")
def test_end_split(ctx):
    """Dòng END bị cắt đôi giữa hai lần gửi; dòng đầu và dòng dữ liệu đến sau một khoảng nghỉ"""
    cli, conn = start(ctx)
    conn.send("200")
    time.sleep(0.1)
    conn.send(" OK\nP01|Mouse|100000|10\nEN")
    time.sleep(0.1)
    conn.send("D")
    time.sleep(0.1)
    conn.send("\n")
    finish(ctx, cli, ["200 OK", "P01|Mouse|100000|10", "END"])


@group("stream")
def test_first_line_then_wait(ctx):
    """Dòng đầu đến trước, dữ liệu đến sau 0.3 giây: client không được thoát sớm"""
    cli, conn = start(ctx)
    conn.send("200 OK\n")
    time.sleep(0.3)
    conn.send("P01|Mouse|100000|10\n")
    time.sleep(0.3)
    conn.send("END\n")
    finish(ctx, cli, ["200 OK", "P01|Mouse|100000|10", "END"])


@group("stream")
@timeout(10)
def test_random_chunks(ctx):
    """Phản hồi 40 dòng cắt thành mảnh ngẫu nhiên 1–7 byte"""
    cli, conn = start(ctx)
    lines = ["200 OK"] + [f"P{i:03d}|Item{i}|{i * 1000}|{i % 17}" for i in range(38)] + ["END"]
    conn.send_chunks(text(lines), ctx.rng, 1, 7, delay=0.001)
    finish(ctx, cli, lines)


@group("stream")
def test_error_then_pipelined_junk_in_one_send(ctx):
    """Dòng lỗi và dữ liệu thừa đến trong một lần gửi: chỉ in dòng lỗi"""
    cli, conn = start(ctx)
    conn.send("404 PRODUCT_NOT_FOUND\n200 OK\nEND\n")
    finish(ctx, cli, ["404 PRODUCT_NOT_FOUND"])


@group("robust")
def test_server_closes_mid_block(ctx):
    """Server đóng kết nối giữa chừng (chưa có END): in những dòng đã có, thoát mã 0"""
    cli, conn = start(ctx)
    conn.send("200 OK\nP01|Mouse|100000|10\nP02|Key")
    time.sleep(0.1)
    conn.close()
    finish(ctx, cli, ["200 OK", "P01|Mouse|100000|10"])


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
    conn.send("200 OK\nP01|Mouse|100000|10\n")
    time.sleep(0.1)
    conn.reset()
    code = cli.wait(timeout=2.0)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0 khi bị reset, nhận được {code}")
    if cli.stdout() != "200 OK\nP01|Mouse|100000|10\n":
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
    """3000 dòng (~100 KB) gửi dồn một lần"""
    cli, conn = start(ctx)
    lines = ["200 OK"] + [f"P{i:05d}|Item number {i}|{i * 100}|{i % 100}" for i in range(3000)] + ["END"]
    conn.send(text(lines))
    finish(ctx, cli, lines)


@group("stress")
@timeout(15)
def test_big_block_chunks(ctx):
    """3000 dòng cắt mảnh ngẫu nhiên 1–400 byte"""
    cli, conn = start(ctx)
    lines = ["200 OK"] + [f"P{i:05d}|Item number {i}|{i * 100}|{i % 100}" for i in range(3000)] + ["END"]
    conn.send_chunks(text(lines), ctx.rng, 1, 400, delay=0)
    finish(ctx, cli, lines)
