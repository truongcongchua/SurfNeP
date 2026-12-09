# Thiết kế: docs/TEST-DESIGN.md. Bộ chấm đóng vai server đặt hàng, client của bài nộp đọc bàn phím (stdin) và in stdout.
import socket
import time

from njlib import WA, Fail, cases, group, sample, timeout
import suite_order as O

LIST_OK = ["200 OK", "P01|Mouse|100000|10", "P02|Keyboard|200000|20", "P03|Monitor|2000000|5", "END"]


def text(lines):
    return "".join(x + "\n" for x in lines)


def start(ctx, greet="200 OK"):
    """Chạy client, nhận kết nối, gửi lời chào; trả về (client, conn). Client chưa được gửi gì trước khi gõ lệnh."""
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port)
    conn = srv.accept()
    if greet is not None:
        conn.send(greet + "\n")
    return cli, conn


def got(conn, cmd, timeout=1.5):
    """Server nhận đúng nguyên văn `cmd` + '\\n'."""
    conn.expect_bytes((cmd + "\n").encode(), timeout=timeout)


def exchange(cli, conn, cmd, reply_lines, shown):
    """Gõ `cmd`, server nhận đúng, server trả `reply_lines`; chờ client in ra (cộng dồn vào `shown`)."""
    cli.write(cmd + "\n")
    got(conn, cmd)
    conn.send(text(reply_lines))
    shown.extend(reply_lines)
    cli.expect_stdout(text(shown), timeout=1.5)


def check_final(cli, shown, code=0, timeout=2.0):
    c = cli.wait(timeout=timeout)
    if c != code:
        raise Fail(WA, f"client phải thoát mã {code}, nhận được {c}")
    out = cli.stdout()
    if out != text(shown):
        raise Fail(WA, f"stdout mong đợi {text(shown)!r:.400}, nhận được {out!r:.400}")


@sample
def test_example(ctx):
    """Một phiên đầy đủ: lời chào, LOGIN, LIST, ORDER, QUIT"""
    cli, conn = start(ctx)
    shown = ["200 OK"]
    cli.expect_stdout("200 OK\n")
    exchange(cli, conn, "LOGIN user01", ["200 OK"], shown)
    exchange(cli, conn, "LIST", LIST_OK, shown)
    exchange(cli, conn, "ORDER P01 2", ["200 OK 200000"], shown)
    exchange(cli, conn, "QUIT", ["200 OK"], shown)
    conn.close()
    check_final(cli, shown)


@sample
def test_wait_for_whole_response(ctx):
    """stdin có sẵn nhiều lệnh: lệnh sau chỉ được gửi sau khi nhận hết phản hồi (tới END) của lệnh trước"""
    cli, conn = start(ctx)
    cli.write("LIST\nORDER P01 1\n")
    got(conn, "LIST")
    conn.send("200 OK\nP01|Mouse|100000|10\nP02|Keyboard|200000|20\n")
    conn.expect_silence(0.4)  # chưa có END: không được gửi ORDER
    conn.send("P03|Monitor|2000000|5\nEND\n")
    got(conn, "ORDER P01 1")
    conn.send("200 OK 100000\n")
    cli.close_stdin()
    check_final(cli, ["200 OK"] + LIST_OK + ["200 OK 100000"])


@group("basic")
def test_greeting_printed_without_input(ctx):
    """Lời chào hiện ra stdout ngay, khi người dùng chưa gõ gì, và client chưa gửi gì"""
    cli, conn = start(ctx)
    cli.expect_stdout("200 OK\n", timeout=1.0)
    conn.expect_silence(0.3)
    cli.close_stdin()
    check_final(cli, ["200 OK"])


@group("basic")
def test_busy_greeting(ctx):
    """Lời chào 503 SERVER_BUSY: in ra, thoát mã 0, không đợi bàn phím"""
    cli, conn = start(ctx, greet="503 SERVER_BUSY")
    conn.close()
    check_final(cli, ["503 SERVER_BUSY"])


@group("basic")
def test_commands_sent_verbatim(ctx):
    """Mỗi dòng gõ vào được gửi nguyên văn + \\n, kể cả lệnh sai và dòng trống; phản hồi được in đủ"""
    cli, conn = start(ctx)
    shown = ["200 OK"]
    exchange(cli, conn, "HELLO", ["400 BAD_REQUEST"], shown)
    exchange(cli, conn, "", ["400 BAD_REQUEST"], shown)
    exchange(cli, conn, "login user01", ["400 BAD_REQUEST"], shown)
    exchange(cli, conn, "LOGIN user99", ["403 INVALID_ACCOUNT"], shown)
    exchange(cli, conn, "ORDER P09 1", ["404 PRODUCT_NOT_FOUND"], shown)
    exchange(cli, conn, "ORDER   P01 1 x", ["400 BAD_REQUEST"], shown)
    cli.close_stdin()
    check_final(cli, shown)


@group("basic")
def test_single_line_responses_do_not_wait_for_end(ctx):
    """LOGIN/ORDER/QUIT-lỗi… có phản hồi một dòng, kể cả bắt đầu bằng 200: không được chờ END"""
    cli, conn = start(ctx)
    cli.write("LOGIN user01\nORDER P01 1\nORDER P03 9\nLOGIN x\n")
    shown = ["200 OK"]
    for cmd, rep in [("LOGIN user01", "200 OK"), ("ORDER P01 1", "200 OK 100000"), ("ORDER P03 9", "409 INSUFFICIENT_STOCK"),
                     ("LOGIN x", "403 INVALID_ACCOUNT")]:
        got(conn, cmd, timeout=0.8)
        conn.send(rep + "\n")
        shown.append(rep)
    cli.close_stdin()
    check_final(cli, shown)


@group("basic")
def test_list_error_is_single_line(ctx):
    """LIST bị lỗi (401): chỉ một dòng, lệnh sau được gửi ngay"""
    cli, conn = start(ctx)
    cli.write("LIST\nLOGIN user01\n")
    got(conn, "LIST")
    conn.send("401 NOT_LOGGED_IN\n")
    got(conn, "LOGIN user01", timeout=0.8)
    conn.send("200 OK\n")
    cli.close_stdin()
    check_final(cli, ["200 OK", "401 NOT_LOGGED_IN", "200 OK"])


@group("basic")
def test_only_exact_list_reads_block(ctx):
    """Chỉ dòng gõ vào ĐÚNG BẰNG LIST mới đọc tới END (dù server trả 200 cho 'LIST x', 'list', 'LISTING')"""
    cli, conn = start(ctx)
    cli.write("LIST x\nlist\nLISTING\nLIST\nORDER P01 1\n")
    shown = ["200 OK"]
    for cmd in ["LIST x", "list", "LISTING"]:
        got(conn, cmd, timeout=0.8)
        conn.send("200 OK\n")
        shown.append("200 OK")
    got(conn, "LIST", timeout=0.8)
    conn.send(text(LIST_OK))
    shown += LIST_OK
    got(conn, "ORDER P01 1", timeout=0.8)
    conn.send("200 OK 100000\n")
    shown.append("200 OK 100000")
    cli.close_stdin()
    check_final(cli, shown)


@group("edge")
def test_long_lines(ctx):
    """Dòng phản hồi dài 1000 byte (LIST và lệnh thường)"""
    cli, conn = start(ctx)
    shown = ["200 OK"]
    exchange(cli, conn, "LIST", ["200 OK", "A" * 999, "B" * 1000, "END"], shown)
    exchange(cli, conn, "ORDER P01 1", ["409 " + "x" * 996], shown)
    cli.close_stdin()
    check_final(cli, shown)


@group("basic")
def test_quit_exits_even_if_stdin_open(ctx):
    """Sau phản hồi của QUIT, client thoát mã 0 dù stdin còn mở và còn dòng chưa đọc"""
    cli, conn = start(ctx)
    cli.write("QUIT\nLIST\n")
    got(conn, "QUIT")
    conn.send("200 OK\n")
    conn.close()
    check_final(cli, ["200 OK", "200 OK"], timeout=1.5)


@group("basic")
def test_stdin_eof_closes_connection(ctx):
    """stdin hết dữ liệu: client đóng kết nối (server thấy EOF) và thoát mã 0"""
    cli, conn = start(ctx)
    shown = ["200 OK"]
    exchange(cli, conn, "LOGIN user01", ["200 OK"], shown)
    cli.close_stdin()
    conn.expect_closed(timeout=1.5)
    check_final(cli, shown)


@group("edge")
def test_last_line_without_newline(ctx):
    """Dòng cuối của stdin không có \\n: vẫn gửi kèm \\n và in phản hồi"""
    cli, conn = start(ctx)
    cli.write("LOGIN user01\nLIST")
    cli.close_stdin()
    got(conn, "LOGIN user01")
    conn.send("200 OK\n")
    got(conn, "LIST", timeout=1.0)
    conn.send(text(LIST_OK))
    check_final(cli, ["200 OK", "200 OK"] + LIST_OK)


@group("edge")
def test_empty_list(ctx):
    """LIST thành công nhưng không có dòng dữ liệu"""
    cli, conn = start(ctx)
    shown = ["200 OK"]
    exchange(cli, conn, "LIST", ["200 OK", "END"], shown)
    cli.close_stdin()
    check_final(cli, shown)


@group("edge")
def test_end_lookalikes(ctx):
    """Dòng dữ liệu ENDING|…, END|…, ' END', 'end', 'END ' không kết thúc LIST"""
    cli, conn = start(ctx)
    shown = ["200 OK"]
    lines = ["200 OK", "ENDING|Mouse|1|1", "END|x|1|2", " END", "end", "END ", "XEND", "200 OK", "END"]
    exchange(cli, conn, "LIST", lines, shown)
    exchange(cli, conn, "LOGIN user01", ["200 OK"], shown)
    cli.close_stdin()
    check_final(cli, shown)


@group("edge")
def test_server_sends_nothing_after_end_until_next_command(ctx):
    """Nhiều phản hồi liên tiếp trên một kết nối, mỗi phản hồi in ra trước khi lệnh sau được gõ"""
    cli, conn = start(ctx)
    shown = ["200 OK"]
    for i in range(6):
        exchange(cli, conn, "LIST", LIST_OK, shown)
        exchange(cli, conn, f"ORDER P01 {i + 1}", [f"200 OK {100000 * (i + 1)}"], shown)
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
def test_greeting_split(ctx):
    """Lời chào đến từng byte rồi mới đủ dòng; lệnh gõ trước đó chưa được phép làm client gửi sớm"""
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port)
    conn = srv.accept()
    conn.send_slowly("200 OK\n", chunk=1, delay=0.05)
    cli.expect_stdout("200 OK\n", timeout=1.5)
    cli.write("LOGIN user01\n")
    got(conn, "LOGIN user01")
    conn.send("200 OK\n")
    cli.close_stdin()
    check_final(cli, ["200 OK", "200 OK"])


@group("stream")
def test_responses_byte_by_byte(ctx):
    """Mọi phản hồi (kể cả LIST) đến từng byte một"""
    cli, conn = start(ctx)
    shown = ["200 OK"]
    for cmd, rep in [("LOGIN user01", ["200 OK"]), ("LIST", LIST_OK), ("ORDER P02 3", ["200 OK 600000"]),
                     ("ORDER P03 9", ["409 INSUFFICIENT_STOCK"]), ("LIST", LIST_OK)]:
        cli.write(cmd + "\n")
        got(conn, cmd)
        conn.send_slowly(text(rep), chunk=1, delay=0.002)
        shown += rep
        cli.expect_stdout(text(shown), timeout=2.0)
    cli.close_stdin()
    check_final(cli, shown)


@group("stream")
def test_end_split_across_sends(ctx):
    """Dòng END bị cắt đôi (EN + D\\n); dòng dữ liệu và END đến sau những khoảng nghỉ"""
    cli, conn = start(ctx)
    cli.write("LIST\nLOGIN user01\n")
    got(conn, "LIST")
    conn.send("200")
    time.sleep(0.1)
    conn.send(" OK\nP01|Mouse|100000|10\nEN")
    time.sleep(0.1)
    conn.expect_silence(0.1)
    conn.send("D")
    time.sleep(0.1)
    conn.expect_silence(0.1)
    conn.send("\n")
    got(conn, "LOGIN user01", timeout=1.0)
    conn.send("200 OK\n")
    cli.close_stdin()
    check_final(cli, ["200 OK", "200 OK", "P01|Mouse|100000|10", "END", "200 OK"])


@group("stream")
def test_responses_glued_in_one_send(ctx):
    """Phản hồi LIST dồn cùng lời chào và các dữ liệu thừa trong cùng một lần gửi: vẫn đúng từng phản hồi"""
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port)
    conn = srv.accept()
    conn.send("200 OK\n")
    cli.expect_stdout("200 OK\n")
    cli.write("LIST\nLOGIN user01\n")
    got(conn, "LIST")
    conn.send(text(LIST_OK))
    got(conn, "LOGIN user01")
    conn.send("200 OK\n")
    cli.close_stdin()
    check_final(cli, ["200 OK"] + LIST_OK + ["200 OK"])


@group("stream")
@timeout(12)
def test_random_chunks_session(ctx):
    """Một phiên 40 lệnh với phản hồi cắt thành mảnh ngẫu nhiên 1–9 byte, so với mô hình"""
    rng = ctx.rng
    m, conn_state = O.Model(), {}
    cli, conn = start(ctx)
    shown = ["200 OK"]
    for _ in range(40):
        cmd = rng.choice(["LIST", "LIST", "ORDER P01 1", "ORDER P02 1", "ORDER P03 1", "LOGIN user01", "HELLO", "LIST x"])
        cli.write(cmd + "\n")
        got(conn, cmd)
        rep, _ = m.run(conn_state, cmd)
        conn.send_chunks(text(rep), rng, 1, 9, delay=0)
        shown += rep
        cli.expect_stdout(text(shown), timeout=2.0)
    cli.close_stdin()
    check_final(cli, shown)


@group("robust")
def test_server_closes_after_command(ctx):
    """Server đóng kết nối sau khi nhận lệnh, không trả lời: client thoát mã 0, không treo ở fgets"""
    cli, conn = start(ctx)
    cli.write("LOGIN user01\n")
    got(conn, "LOGIN user01")
    conn.close()
    check_final(cli, ["200 OK"], timeout=1.5)


@group("robust")
def test_server_closes_mid_list(ctx):
    """Server đóng giữa chừng phản hồi LIST: in những dòng đã nhận, thoát mã 0"""
    cli, conn = start(ctx)
    cli.write("LIST\n")
    got(conn, "LIST")
    conn.send("200 OK\nP01|Mouse|100000|10\nP02|Key")
    time.sleep(0.1)
    conn.close()
    check_final(cli, ["200 OK", "200 OK", "P01|Mouse|100000|10"], timeout=1.5)


@group("robust")
def test_server_reset(ctx):
    """Server reset kết nối khi client đang chờ phản hồi: thoát mã 0, không treo"""
    cli, conn = start(ctx)
    cli.write("LIST\n")
    got(conn, "LIST")
    time.sleep(0.05)
    conn.reset()
    check_final(cli, ["200 OK"], timeout=1.5)


@group("robust")
def test_server_closes_while_idle(ctx):
    """Server đóng kết nối khi người dùng chưa gõ gì: lệnh gõ sau đó không làm client hỏng; client thoát mã 0"""
    cli, conn = start(ctx)
    cli.expect_stdout("200 OK\n")
    conn.close()
    time.sleep(0.2)
    cli.write("LIST\n")
    check_final(cli, ["200 OK"], timeout=2.0)


@group("stress")
@timeout(20)
def test_many_commands_and_big_list(ctx):
    """300 lệnh liên tiếp, trong đó LIST dài 2000 dòng"""
    cli, conn = start(ctx)
    shown = ["200 OK"]
    big = ["200 OK"] + [f"P{i:04d}|Item number {i}|{i * 10}|{i % 50}" for i in range(2000)] + ["END"]
    cmds = []
    for i in range(300):
        cmds.append("LIST" if i % 100 == 50 else f"ORDER P01 {i + 1}")
    cli.write("".join(c + "\n" for c in cmds))
    for c in cmds:
        got(conn, c, timeout=3.0)
        rep = big if c == "LIST" else [f"200 OK {100000 * 7}"]
        conn.send(text(rep))
        shown += rep
    cli.close_stdin()
    check_final(cli, shown, timeout=5.0)


@group("edge")
def test_long_reply_lines(ctx):
    """Dòng phản hồi dài 1000 byte, và dòng có ký tự '%' (không được hiểu là định dạng printf)"""
    cli, conn = start(ctx)
    shown = ["200 OK"]
    cli.expect_stdout("200 OK\n")
    exchange(cli, conn, "LOGIN user01", ["200 OK " + "x" * 992], shown)
    exchange(cli, conn, "LIST", ["200 OK", "P99|" + "y" * 995, "END"], shown)
    exchange(cli, conn, "ORDER P01 1", ["200 OK 100% xong %s %d %x"], shown)
    exchange(cli, conn, "QUIT", ["200 OK"], shown)
    conn.close()
    check_final(cli, shown)
