# Bộ chấm đóng vai server giao thức dòng của project. Chương trình: ./cli <host> <cổng>
import time

from njlib import WA, Fail, group, sample, timeout


def start(ctx):
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port)
    return cli, srv.accept(timeout=3.0)


def lines(cli):
    return [l for l in cli.stdout().split("\n") if l != ""]


def expect_out(cli, want, timeout=2.0):
    deadline = time.monotonic() + timeout
    while True:
        got = lines(cli)
        if got[:len(want)] == want and len(got) == len(want):
            return
        if time.monotonic() > deadline:
            raise Fail(WA, f"stdout {got!r}, mong đợi {want!r}")
        time.sleep(0.02)


@sample
def test_example(ctx):
    """Ví dụ trong đề: gõ HELLO 1 cli, client gửi HELLO|1|1|cli (tự đánh số id từ 1) và in phản hồi"""
    cli, c = start(ctx)
    cli.write("HELLO 1 cli\n")
    c.expect_line("HELLO|1|1|cli")
    c.send("RES|1|100|OK|1.0|1797300000|900\n")
    cli.write("PING\n")
    c.expect_line("PING|2")
    c.send("RES|2|100|PONG|1797300001\n")
    expect_out(cli, ["100 OK [1.0] [1797300000] [900]", "100 PONG [1797300001]"])


@sample
def test_push_printed_immediately(ctx):
    """Tin PUSH in ngay khi tới, kể cả lúc người dùng không gõ gì"""
    cli, c = start(ctx)
    c.send("PUSH|ORDER|55|EXPIRED|3|Don 55 het han\n")
    expect_out(cli, ["! ORDER 55 EXPIRED 3 Don 55 het han"], timeout=1.0)


@group("basic")
def test_multiline_block(ctx):
    """Phản hồi 101: dòng đầu rồi đúng n dòng ROW in liền nhau (các trường cách nhau ' | ')"""
    cli, c = start(ctx)
    cli.write("SEARCH HAN SGN 2026-12-20 x 1 ECONOMY\n")
    c.expect_line("SEARCH|1|HAN|SGN|2026-12-20|x|1|ECONOMY")
    c.send("RES|1|101|OK|2\nROW|1|OUT|101|VJ123\nROW|1|OUT|87|VN213\n")
    expect_out(cli, ["101 OK [2]", "  OUT | 101 | VJ123", "  OUT | 87 | VN213"])


@group("basic")
def test_escaping_both_ways(ctx):
    """Tham số có % hoặc | được thoát khi gửi; trường nhận được giải mã %XX"""
    cli, c = start(ctx)
    cli.write("LOGIN hien a%b\n")
    c.expect_line("LOGIN|1|hien|a%25b")
    c.send("RES|1|203|Sai mat khau|x%7Cy\n")
    expect_out(cli, ["203 Sai mat khau [x|y]"])


@group("edge")
def test_responses_matched_by_id_not_order(ctx):
    """Phản hồi về sai thứ tự vẫn khớp đúng id: mỗi phản hồi in một lần, không treo"""
    cli, c = start(ctx)
    cli.write("PING\nPING\nPING\n")
    for i in (1, 2, 3):
        c.expect_line(f"PING|{i}")
    c.send("RES|3|100|PONG|3\nRES|1|100|PONG|1\nRES|2|100|PONG|2\n")
    expect_out(cli, ["100 PONG [3]", "100 PONG [1]", "100 PONG [2]"])


@group("edge")
def test_sixteen_pending_limit(ctx):
    """Không gửi quá 16 yêu cầu chờ phản hồi: yêu cầu thứ 17 chỉ được gửi sau khi có một phản hồi"""
    cli, c = start(ctx)
    cli.write("PING\n" * 20)
    for i in range(1, 17):
        c.expect_line(f"PING|{i}")
    c.expect_silence(0.4)
    c.send("RES|1|100|PONG|1\n")
    c.expect_line("PING|17")
    c.expect_silence(0.2)
    for i in range(2, 5):
        c.send(f"RES|{i}|100|PONG|{i}\n")
    for i in (18, 19, 20):
        c.expect_line(f"PING|{i}")


@group("edge")
def test_push_while_waiting_and_blank_lines(ctx):
    """Dòng trống bị bỏ qua (không tốn id); PUSH đến trước phản hồi vẫn in đúng thứ tự"""
    cli, c = start(ctx)
    cli.write("\n   \nPING\n")
    c.expect_line("PING|1")
    c.send("PUSH|SESSION|KICKED|x\nRES|1|100|PONG|1\n")
    expect_out(cli, ["! SESSION KICKED x", "100 PONG [1]"])


@group("edge")
def test_server_close(ctx):
    """Server đóng kết nối: client in thông báo rồi thoát mã 0, không treo dù stdin còn mở"""
    cli, c = start(ctx)
    c.close()
    code = cli.wait(timeout=3)
    if code != 0 or "Server da dong ket noi" not in cli.stdout():
        raise Fail(WA, f"mã thoát {code}, stdout {cli.stdout()!r}")


@group("edge")
@timeout(8)
def test_eof_waits_for_pending_then_exits(ctx):
    """Hết stdin: chờ nốt phản hồi đang chờ rồi thoát mã 0"""
    cli, c = start(ctx)
    cli.write("PING\n")
    cli.close_stdin()
    c.expect_line("PING|1")
    time.sleep(0.3)
    c.send("RES|1|100|PONG|1\n")
    if cli.wait(timeout=3) != 0:
        raise Fail(WA, "phải thoát mã 0")
    expect_out(cli, ["100 PONG [1]"], timeout=0.5)


@group("robust")
def test_split_bytes_and_password_never_echoed(ctx):
    """Phản hồi đến từng byte vẫn đúng; mật khẩu gõ vào không bao giờ xuất hiện trên stdout"""
    cli, c = start(ctx)
    cli.write("LOGIN hien MatKhau123\n")
    c.expect_line("LOGIN|1|hien|MatKhau123")
    c.send_slowly("RES|1|100|OK|7|hien|0|tok\n", chunk=1, delay=0.003)
    expect_out(cli, ["100 OK [7] [hien] [0] [tok]"])
    if "MatKhau123" in cli.stdout():
        raise Fail(WA, "mật khẩu bị in ra")
