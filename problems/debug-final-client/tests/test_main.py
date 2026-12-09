# Thiết kế: docs/TEST-DESIGN.md. Bộ chấm đóng vai server bãi xe (KHÔNG có lời chào, mọi phản hồi một dòng).
# Dùng chung các hàm start/got/exchange/check_final với judge/runner/suite_exam_client.py; mô hình: suite_park.py.
import socket
import time

from njlib import WA, Fail, group, sample, timeout
import suite_park as P
from suite_exam_client import check_final, exchange, got, start, text

LIST_5 = P.list_line({5: "x"})
SESSION = [("LOGIN user01 123456", "200 OK"), ("PARK 5", "200 OK 5"), ("LIST", LIST_5), ("MY_SLOT", "200 OK 5"),
           ("LEAVE 5", "200 OK 5"), ("QUIT", "200 OK")]
SINGLES = [("LOGIN user01 123456", "200 OK"), ("PARK 5", "200 OK 5"), ("MY_SLOT", "200 OK 5"),
           ("LIST", P.list_line({})), ("LEAVE 9", "409 CONFLICT SLOT_FREE"), ("LOGIN user01 0", "401 UNAUTHORIZED BAD_CREDENTIALS")]


def begin(ctx):
    """Server đã nhận kết nối nhưng KHÔNG gửi gì (không có lời chào)."""
    return start(ctx, greet=None)


@sample
def test_example(ctx):
    """Ví dụ trong đề: một phiên đầy đủ, kết thúc bằng QUIT"""
    cli, conn = begin(ctx)
    shown = []
    for cmd, rep in SESSION:
        exchange(cli, conn, cmd, [rep], shown)
    conn.close()
    check_final(cli, shown)


@sample
def test_wait_for_whole_response(ctx):
    """stdin có sẵn nhiều lệnh: lệnh sau chỉ được gửi sau khi nhận đủ dòng phản hồi của lệnh trước"""
    cli, conn = begin(ctx)
    cli.write("LIST\nMY_SLOT\n")
    got(conn, "LIST")
    conn.send("200 OK 1:FREE,2:FRE")
    conn.expect_silence(0.4)  # dòng chưa xong: không được gửi lệnh sau
    conn.send("E\n")
    got(conn, "MY_SLOT")
    conn.send("200 OK NONE\n")
    cli.close_stdin()
    check_final(cli, ["200 OK 1:FREE,2:FREE", "200 OK NONE"])


@group("basic")
def test_no_greeting_and_silent_start(ctx):
    """Server không chào: client không gửi gì và không in gì khi người dùng chưa gõ; rồi gõ lệnh đầu tiên bình thường"""
    cli, conn = begin(ctx)
    conn.expect_silence(0.5)
    shown = []
    exchange(cli, conn, "LIST", [SESSION[2][1]], shown)
    cli.close_stdin()
    check_final(cli, shown)


@group("basic")
def test_commands_sent_verbatim(ctx):
    """Mỗi dòng gõ vào được gửi nguyên văn + \\n (kể cả lệnh sai, dòng trống, khoảng trắng thừa); phản hồi in đủ"""
    cli, conn = begin(ctx)
    shown = []
    for cmd in ["HELLO", "", "list", "  LIST", "PARK 5  x  y", "QUIT now", "quit", "LOGIN"]:
        exchange(cli, conn, cmd, ["400 BAD_REQUEST"], shown)
    cli.close_stdin()
    check_final(cli, shown)


@group("basic")
def test_every_response_is_one_line(ctx):
    """Mọi phản hồi chỉ một dòng, kể cả bắt đầu bằng 200 và cả LIST: không được chờ thêm dòng nào"""
    cli, conn = begin(ctx)
    cli.write("".join(c + "\n" for c, _ in SINGLES))
    shown = []
    for cmd, rep in SINGLES:
        got(conn, cmd, timeout=0.8)
        conn.send(rep + "\n")
        shown.append(rep)
    cli.close_stdin()
    check_final(cli, shown)


@group("basic")
def test_quit_exits_even_if_stdin_open(ctx):
    """Sau phản hồi của dòng đúng bằng QUIT, client thoát mã 0 dù stdin còn mở và còn dòng chưa đọc"""
    cli, conn = begin(ctx)
    cli.write("QUIT\nLIST\n")
    got(conn, "QUIT")
    conn.send("200 OK\n")
    check_final(cli, ["200 OK"], timeout=1.5)
    conn.expect_closed(timeout=1.5)


@group("basic")
def test_quit_lookalikes_do_not_exit(ctx):
    """QUIT x, quit, QUIT␠... không phải QUIT: in phản hồi rồi vẫn nhận lệnh tiếp"""
    cli, conn = begin(ctx)
    shown = []
    for cmd in ["QUIT x", "quit", "QUIT ", "QUITE", "Quit"]:
        exchange(cli, conn, cmd, ["400 BAD_REQUEST"], shown)
    exchange(cli, conn, "LIST", [LIST_5], shown)
    cli.close_stdin()
    check_final(cli, shown)


@group("basic")
def test_stdin_eof_closes_connection(ctx):
    """stdin hết dữ liệu: client đóng kết nối (server thấy EOF) và thoát mã 0"""
    cli, conn = begin(ctx)
    shown = []
    exchange(cli, conn, "LIST", [LIST_5], shown)
    cli.close_stdin()
    conn.expect_closed(timeout=1.5)
    check_final(cli, shown)


@group("edge")
def test_last_line_without_newline(ctx):
    """Dòng cuối của stdin không có \\n: vẫn gửi kèm \\n và in phản hồi"""
    cli, conn = begin(ctx)
    cli.write("MY_SLOT\nLIST")
    cli.close_stdin()
    got(conn, "MY_SLOT")
    conn.send("200 OK NONE\n")
    got(conn, "LIST", timeout=1.0)
    conn.send(LIST_5 + "\n")
    check_final(cli, ["200 OK NONE", LIST_5])


@group("edge")
def test_long_lines(ctx):
    """Dòng phản hồi dài 1000 byte; lệnh gõ dài 900 byte vẫn gửi đủ"""
    cli, conn = begin(ctx)
    shown = []
    exchange(cli, conn, "PARK " + "9" * 895, ["400 " + "x" * 996], shown)
    exchange(cli, conn, "LIST", ["200 " + "y" * 996], shown)
    cli.close_stdin()
    check_final(cli, shown)


@group("edge")
def test_many_exchanges(ctx):
    """Nhiều phản hồi liên tiếp, mỗi phản hồi in ra trước khi lệnh sau được gõ"""
    cli, conn = begin(ctx)
    shown = []
    for i in range(8):
        cmd, rep = SINGLES[i % len(SINGLES)]
        exchange(cli, conn, cmd, [rep], shown)
    cli.close_stdin()
    check_final(cli, shown)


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


@group("stream")
def test_response_byte_by_byte(ctx):
    """Mọi phản hồi (kể cả LIST dài) đến từng byte một"""
    cli, conn = begin(ctx)
    shown = []
    for cmd, rep in [SINGLES[0], ("LIST", LIST_5), SINGLES[4]]:
        cli.write(cmd + "\n")
        got(conn, cmd)
        conn.send_slowly(rep + "\n", chunk=1, delay=0.003)
        shown.append(rep)
        cli.expect_stdout(text(shown), timeout=2.0)
    cli.close_stdin()
    check_final(cli, shown)


@group("stream")
def test_response_split_at_worst_places(ctx):
    """Dòng phản hồi bị cắt ngay sau ký tự đầu, giữa dòng và ngay trước '\\n'; có những khoảng nghỉ"""
    cli, conn = begin(ctx)
    cli.write("LIST\nMY_SLOT\n")
    got(conn, "LIST")
    rep = LIST_5 + "\n"
    prev = 0
    for k in (1, len(rep) // 2, len(rep) - 1):
        conn.send(rep[prev:k])
        prev = k
        time.sleep(0.1)
        conn.expect_silence(0.05)
    conn.send(rep[prev:])
    got(conn, "MY_SLOT", timeout=1.0)
    conn.send("200 OK 5\n")
    cli.close_stdin()
    check_final(cli, [LIST_5, "200 OK 5"])


@group("stream")
@timeout(12)
def test_random_chunks_session(ctx):
    """Phiên 60 lệnh ngẫu nhiên, phản hồi (theo mô hình server bãi xe) cắt mảnh ngẫu nhiên 1–9 byte"""
    rng = ctx.rng
    m, st = P.Model(), {}
    cli, conn = begin(ctx)
    shown = []
    n = 0
    while n < 60:
        cmd = P.random_line(rng)
        if cmd == "QUIT":
            continue
        n += 1
        cli.write(cmd + "\n")
        got(conn, cmd)
        rep, _ = m.run(st, cmd)
        conn.send_chunks(text(rep), rng, 1, 9, delay=0)
        shown += rep
        cli.expect_stdout(text(shown), timeout=2.0)
    cli.close_stdin()
    check_final(cli, shown)


@group("robust")
def test_server_closes_after_command(ctx):
    """Server đóng sau khi nhận lệnh, không trả lời: client thoát mã 0, không treo ở fgets"""
    cli, conn = begin(ctx)
    cli.write("LIST\n")
    got(conn, "LIST")
    conn.close()
    check_final(cli, [], timeout=1.5)


@group("robust")
def test_server_closes_mid_line(ctx):
    """Server đóng giữa dòng phản hồi: không in dòng dở, thoát mã 0"""
    cli, conn = begin(ctx)
    cli.write("LIST\n")
    got(conn, "LIST")
    conn.send("200 OK 1:FREE,2:FR")
    time.sleep(0.1)
    conn.close()
    check_final(cli, [], timeout=1.5)


@group("robust")
def test_server_reset(ctx):
    """Server reset khi client đang chờ phản hồi: thoát mã 0, không treo"""
    cli, conn = begin(ctx)
    cli.write("LIST\n")
    got(conn, "LIST")
    time.sleep(0.05)
    conn.reset()
    check_final(cli, [], timeout=1.5)


@group("robust")
def test_server_closes_while_idle(ctx):
    """Server đóng khi người dùng chưa gõ gì; lệnh gõ sau đó (kể cả nhiều dòng) không làm client treo"""
    cli, conn = begin(ctx)
    shown = []
    exchange(cli, conn, "LIST", [LIST_5], shown)
    conn.close()
    time.sleep(0.2)
    cli.write("LIST\nMY_SLOT\nLEAVE 5\n")
    check_final(cli, shown, timeout=2.0)


@group("robust")
def test_server_closes_idle_stdin_open(ctx):
    """Server đóng kết nối và người dùng không gõ nữa: client vẫn đang chờ bàn phím là được, nhưng khi gõ thì phải thoát mã 0"""
    cli, conn = begin(ctx)
    conn.close()
    time.sleep(0.2)
    cli.write("PARK 5\n")
    check_final(cli, [], timeout=2.0)


@group("stress")
@timeout(20)
def test_many_commands(ctx):
    """300 lệnh liên tiếp trong một lần cấp stdin, mỗi lệnh chờ đúng một dòng phản hồi"""
    cli, conn = begin(ctx)
    shown = []
    cmds = [SINGLES[i % len(SINGLES)] for i in range(300)]
    cli.write("".join(c + "\n" for c, _ in cmds))
    for c, rep in cmds:
        got(conn, c, timeout=3.0)
        conn.send(rep + "\n")
        shown.append(rep)
    cli.close_stdin()
    check_final(cli, shown, timeout=5.0)
