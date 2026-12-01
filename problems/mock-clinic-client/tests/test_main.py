# Thiết kế: docs/TEST-DESIGN.md. Bộ chấm đóng vai server UDP đặt lịch khám (mô hình: judge/runner/suite_clinic.py).
import time

from njlib import WA, Fail, group, sample, timeout
import suite_clinic as K

SLOTS = "200 OK\n" + "".join(t + "\n" for t in K.TIMES) + "END\n"


def start(ctx):
    srv = ctx.mock_udp_server()
    cli = ctx.run_client("127.0.0.1", srv.port)
    return cli, srv


def finish(cli, want_out, code=0, timeout=2.0):
    c = cli.wait(timeout=timeout)
    if c != code:
        raise Fail(WA, f"client phải thoát mã {code}, nhận được {c}")
    out = cli.stdout()
    if out != want_out:
        raise Fail(WA, f"stdout mong đợi {want_out!r:.400}, nhận được {out!r:.400}")


def exchange(cli, srv, line, reply, shown):
    cli.write(line + "\n")
    srv.expect(line.encode())
    srv.reply(reply)
    shown.append(reply if reply.endswith("\n") else reply + "\n")
    cli.expect_stdout("".join(shown), timeout=1.5)


@sample
def test_example(ctx):
    """Một phiên: mỗi dòng một datagram (không có \\n), in nguyên phản hồi (kể cả nhiều dòng), QUIT thì thoát"""
    cli, srv = start(ctx)
    shown = []
    m = K.Model()
    for line in ["SLOTS D1", "BOOK D1 08:30", "LOGIN bn01", "BOOK D1 08:30", "BOOK D1 09:00", "BOOK D2 08:30", "MINE",
                 "QUIT"]:
        exchange(cli, srv, line, m.run("c", line), shown)
    finish(cli, "".join(shown))


@sample
def test_retransmit_once(ctx):
    """Datagram đầu bị mất (server im lặng): sau ~1 giây client gửi lại đúng datagram đó; phản hồi chỉ in một lần"""
    cli, srv = start(ctx)
    cli.write("LOGIN bn01\n")
    srv.expect(b"LOGIN bn01")
    t0 = time.monotonic()
    srv.expect(b"LOGIN bn01", timeout=2.0)
    dt = time.monotonic() - t0
    if dt < 0.8:
        raise Fail(WA, f"client gửi lại quá sớm ({dt:.2f}s); phải chờ khoảng 1 giây")
    srv.reply("200 OK\n")
    cli.expect_stdout("200 OK\n")
    srv.expect_nothing(1.3)  # đã có phản hồi thì không gửi lại nữa
    cli.close_stdin()
    finish(cli, "200 OK\n")


@group("basic")
@timeout(10)
def test_three_tries_then_timeout(ctx):
    """Server im lặng: gửi đúng 3 lần, cách nhau ~1 giây, rồi in TIMEOUT và xử lý dòng sau"""
    cli, srv = start(ctx)
    cli.write("MINE\nSLOTS D2\n")
    times = []
    for _ in range(3):
        srv.expect(b"MINE", timeout=2.0)
        times.append(time.monotonic())
    gaps = [b - a for a, b in zip(times, times[1:])]
    if any(g < 0.8 or g > 1.6 for g in gaps):
        raise Fail(WA, f"khoảng cách giữa các lần gửi phải ~1 giây, đo được {[round(g, 2) for g in gaps]}")
    srv.expect(b"SLOTS D2", timeout=1.8)  # không có lần gửi MINE thứ 4
    srv.reply(SLOTS)
    cli.close_stdin()
    finish(cli, "TIMEOUT\n" + SLOTS, timeout=3)


@group("basic")
@timeout(10)
def test_reply_on_third_try(ctx):
    """Server chỉ trả lời lần gửi thứ 3: in phản hồi, không in TIMEOUT"""
    cli, srv = start(ctx)
    cli.write("LOGIN bn02\n")
    for _ in range(3):
        srv.expect(b"LOGIN bn02", timeout=2.0)
    srv.reply("200 OK\n")
    cli.close_stdin()
    finish(cli, "200 OK\n", timeout=3)


@group("basic")
def test_empty_lines_skipped_and_crlf(ctx):
    """Dòng trống không gửi gì, không in gì; \\r\\n cuối dòng được bỏ"""
    cli, srv = start(ctx)
    cli.write("\n\r\nLOGIN bn03\r\n\n")
    srv.expect(b"LOGIN bn03")
    srv.reply("200 OK\n")
    srv.expect_nothing(0.3)
    cli.close_stdin()
    finish(cli, "200 OK\n")


@group("basic")
def test_line_verbatim(ctx):
    """Dòng gửi đi giữ nguyên nội dung (dấu cách thừa, chữ thường, lệnh sai) — chỉ bỏ \\n và \\r cuối"""
    cli, srv = start(ctx)
    shown = []
    for line in ["  SLOTS D1", "book d1 08:00", "BOOK  D1  08:00 ", "HELLO\tWORLD", "x" * 1000]:
        exchange(cli, srv, line, "400 BAD_REQUEST\n", shown)
    cli.close_stdin()
    finish(cli, "".join(shown))


@group("basic")
def test_quit_exits_with_stdin_open(ctx):
    """Sau phản hồi của QUIT, client thoát mã 0 dù stdin còn dòng"""
    cli, srv = start(ctx)
    cli.write("QUIT\nMINE\n")
    srv.expect(b"QUIT")
    srv.reply("200 OK\n")
    finish(cli, "200 OK\n", timeout=1.5)
    srv.expect_nothing(0.2)


@group("basic")
@timeout(10)
def test_quit_timeout_still_exits(ctx):
    """QUIT không có phản hồi sau 3 lần gửi: in TIMEOUT rồi vẫn thoát"""
    cli, srv = start(ctx)
    cli.write("QUIT\nMINE\n")
    for _ in range(3):
        srv.expect(b"QUIT", timeout=2.0)
    finish(cli, "TIMEOUT\n", timeout=2.5)


@group("basic")
def test_stdin_eof(ctx):
    """Hết stdin: thoát mã 0"""
    cli, srv = start(ctx)
    shown = []
    exchange(cli, srv, "SLOTS D3", SLOTS, shown)
    cli.close_stdin()
    finish(cli, "".join(shown))


@group("edge")
def test_reply_without_newline(ctx):
    """Datagram phản hồi không kết thúc bằng \\n: in thêm một \\n; phản hồi rỗng: in một dòng trống"""
    cli, srv = start(ctx)
    cli.write("MINE\n")
    srv.expect(b"MINE")
    srv.reply("401 NOT_LOGGED_IN")
    cli.expect_stdout("401 NOT_LOGGED_IN\n")
    cli.write("X\n")
    srv.expect(b"X")
    srv.reply(b"")
    cli.close_stdin()
    finish(cli, "401 NOT_LOGGED_IN\n\n")


@group("edge")
def test_big_reply(ctx):
    """Phản hồi 6000 byte trong một datagram: in đủ"""
    cli, srv = start(ctx)
    big = "200 OK\n" + "".join(f"D1|{i:05d}" + "x" * 40 + "\n" for i in range(120)) + "END\n"
    cli.write("MINE\n")
    srv.expect(b"MINE")
    srv.reply(big)
    cli.close_stdin()
    finish(cli, big)


@group("edge")
def test_last_line_without_newline(ctx):
    """Dòng cuối của stdin không có \\n vẫn được gửi"""
    cli, srv = start(ctx)
    cli.write("LOGIN bn04\nMINE")
    cli.close_stdin()
    srv.expect(b"LOGIN bn04")
    srv.reply("200 OK\n")
    srv.expect(b"MINE")
    srv.reply("200 OK\nEND\n")
    finish(cli, "200 OK\n200 OK\nEND\n")


@group("edge")
def test_bad_ip(ctx):
    """Địa chỉ IP không hợp lệ: báo lỗi, thoát mã khác 0"""
    cli = ctx.run_client("999.1.2.3", 9)
    code = cli.wait(timeout=3)
    if code <= 0:
        raise Fail(WA, f"client phải thoát mã dương khác 0, nhận được {code}")


@group("stream")
def test_no_waiting_for_more(ctx):
    """Một datagram là trọn phản hồi: không chờ thêm (kể cả khi phản hồi nhiều dòng), lệnh sau gửi ngay"""
    cli, srv = start(ctx)
    cli.write("SLOTS D1\nMINE\n")
    srv.expect(b"SLOTS D1")
    srv.reply("200 OK\n08:00\n")  # thiếu END nhưng vẫn là một phản hồi trọn vẹn
    srv.expect(b"MINE", timeout=0.6)
    srv.reply("200 OK\nEND\n")
    cli.close_stdin()
    finish(cli, "200 OK\n08:00\n200 OK\nEND\n")


@group("stress")
@timeout(15)
def test_long_session_vs_model(ctx):
    """200 lệnh ngẫu nhiên, server giả trả lời theo mô hình"""
    rng = ctx.rng
    m = K.Model()
    cli, srv = start(ctx)
    lines = [x for x in (K.random_line(rng) for _ in range(260)) if x.strip() and x != "QUIT"][:200]
    cli.write("".join(x + "\n" for x in lines))
    out = ""
    for x in lines:
        srv.expect(x.encode(), timeout=1.5)
        r = m.run("c", x)
        srv.reply(r)
        out += r
    cli.close_stdin()
    finish(cli, out, timeout=3)
