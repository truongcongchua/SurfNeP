# Thiết kế: docs/TEST-DESIGN.md. Bộ chấm đóng vai server cổng thanh toán (KHÔNG có lời chào, mọi phản hồi một dòng).
# Dùng chung các hàm start/got/exchange/check_final với judge/runner/suite_exam_client.py; mô hình: suite_pay.py.
import socket
import time

from njlib import WA, Fail, cases, group, sample, timeout
import suite_pay as P
from suite_exam_client import check_final, exchange, got, start, text

CODE = "ORD0007"
PEND = f"200 OK {CODE} PENDING 5000"
PAID = f"200 OK {CODE} PAID 5000"
LIST_1 = f"200 OK {CODE}:PENDING"
SINGLES = [("LOGIN user01 123456", "200 OK"), ("ORDER 5000", f"200 OK {CODE}"), ("LIST", LIST_1), ("STATUS " + CODE, PEND),
           ("CANCEL ORD0009", "409 CONFLICT ORDER_NOT_FOUND"), ("LOGIN user01 0", "401 UNAUTHORIZED BAD_CREDENTIALS")]
MIN_GAP, MAX_GAP = 0.7, 1.8  # khoảng cách giữa phản hồi PENDING và lần hỏi lại: đúng 1 giây (có sai số)


def begin(ctx):
    """Server đã nhận kết nối nhưng KHÔNG gửi gì (không có lời chào)."""
    return start(ctx, greet=None)


def ask_status(cli, conn, code=CODE, n=3, timeout=0.7):
    """Gõ `WAIT code n`: client phải gửi ngay `STATUS code` (chứ không phải dòng WAIT)."""
    cli.write(f"WAIT {code} {n}\n")
    got(conn, f"STATUS {code}", timeout=timeout)


def pending_then_ask(cli, conn, shown, reply=PEND, code=CODE):
    """Server trả `reply` (vẫn PENDING): client phải hỏi lại sau khoảng 1 giây, và chưa được in gì."""
    t = time.monotonic()
    conn.send(reply + "\n")
    got(conn, f"STATUS {code}", timeout=MAX_GAP)
    dt = time.monotonic() - t
    if dt < MIN_GAP:
        raise Fail(WA, f"client hỏi lại sau {dt:.2f}s: phải đợi khoảng 1 giây giữa hai lần hỏi (không hỏi dồn dập)")
    out = cli.stdout()
    if out != text(shown):
        raise Fail(WA, f"khi còn đang chờ, client chỉ được in kết quả cuối; stdout lúc này là {out!r}")


@sample
def test_example(ctx):
    """Ví dụ trong đề: tạo đơn rồi WAIT tới khi bank xác nhận"""
    cli, conn = begin(ctx)
    shown = []
    exchange(cli, conn, "LOGIN user01 123456", ["200 OK"], shown)
    exchange(cli, conn, "ORDER 5000", [f"200 OK {CODE}"], shown)
    ask_status(cli, conn, n=5)
    pending_then_ask(cli, conn, shown)
    pending_then_ask(cli, conn, shown)
    conn.send(PAID + "\n")
    shown.append(PAID)
    cli.expect_stdout(text(shown), timeout=1.0)
    exchange(cli, conn, "LIST", [f"200 OK {CODE}:PAID"], shown)
    exchange(cli, conn, "QUIT", ["200 OK"], shown)
    conn.close()
    check_final(cli, shown)


@sample
def test_wait_gives_up_and_prints_last(ctx):
    """WAIT ORD0007 2: hỏi tối đa 3 lần (ngay, sau 1 giây, sau 2 giây); vẫn PENDING thì in đúng dòng cuối rồi nhận lệnh tiếp"""
    cli, conn = begin(ctx)
    shown = []
    ask_status(cli, conn, n=2)
    pending_then_ask(cli, conn, shown)
    pending_then_ask(cli, conn, shown)
    last = f"200 OK {CODE} PENDING 5001"
    conn.send(last + "\n")
    shown.append(last)
    cli.expect_stdout(text(shown), timeout=1.0)
    conn.expect_silence(1.5)  # đã hết lượt: không hỏi thêm
    exchange(cli, conn, "LIST", [LIST_1], shown)
    cli.close_stdin()
    check_final(cli, shown)


@group("basic")
def test_no_greeting_and_silent_start(ctx):
    """Server không chào: client không gửi gì và không in gì khi người dùng chưa gõ; rồi gõ lệnh đầu tiên bình thường"""
    cli, conn = begin(ctx)
    conn.expect_silence(0.5)
    shown = []
    exchange(cli, conn, "LIST", [LIST_1], shown)
    cli.close_stdin()
    check_final(cli, shown)


@group("basic")
def test_commands_sent_verbatim(ctx):
    """Mỗi dòng gõ vào được gửi nguyên văn + \\n (kể cả lệnh sai, dòng trống, khoảng trắng thừa); phản hồi in đủ"""
    cli, conn = begin(ctx)
    shown = []
    for cmd in ["HELLO", "", "list", "  LIST", "ORDER 5  x  y", "QUIT now", "quit", "CONFIRM"]:
        exchange(cli, conn, cmd, ["400 BAD_REQUEST"], shown)
    cli.close_stdin()
    check_final(cli, shown)


@group("basic")
def test_every_response_is_one_line(ctx):
    """Mọi phản hồi chỉ một dòng, kể cả bắt đầu bằng 200: không được chờ thêm dòng nào"""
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
    """QUIT x, quit, 'QUIT ' không phải QUIT: in phản hồi rồi vẫn nhận lệnh tiếp"""
    cli, conn = begin(ctx)
    shown = []
    for cmd in ["QUIT x", "quit", "QUIT ", "QUITE", "Quit"]:
        exchange(cli, conn, cmd, ["400 BAD_REQUEST"], shown)
    exchange(cli, conn, "LIST", [LIST_1], shown)
    cli.close_stdin()
    check_final(cli, shown)


@group("basic")
def test_stdin_eof_closes_connection(ctx):
    """stdin hết dữ liệu: client đóng kết nối (server thấy EOF) và thoát mã 0"""
    cli, conn = begin(ctx)
    shown = []
    exchange(cli, conn, "LIST", [LIST_1], shown)
    cli.close_stdin()
    conn.expect_closed(timeout=1.5)
    check_final(cli, shown)


@group("basic")
def test_wait_stops_immediately_on_first_non_pending(ctx):
    """Phản hồi đầu tiên đã là PAID: in đúng một dòng, không ngủ, không hỏi lại; lệnh sau gửi ngay"""
    cli, conn = begin(ctx)
    shown = []
    ask_status(cli, conn, n=5)
    t = time.monotonic()
    conn.send(PAID + "\n")
    shown.append(PAID)
    cli.expect_stdout(text(shown), timeout=0.5)
    cli.write("LIST\n")
    got(conn, "LIST", timeout=0.6)
    if time.monotonic() - t > 1.0:
        raise Fail(WA, "client chờ không cần thiết sau khi đã nhận kết quả cuối")
    conn.send(LIST_1 + "\n")
    shown.append(LIST_1)
    conn.expect_silence(1.3)  # không có lần hỏi thừa nào
    cli.close_stdin()
    check_final(cli, shown)


STOP_FINALS = ["200 OK {c} PAID 5000", "200 OK {c} FAILED 5000", "200 OK {c} CANCELLED 5000", "409 CONFLICT ORDER_NOT_FOUND",
               "409 CONFLICT NOT_YOUR_ORDER", "400 BAD_REQUEST", "401 UNAUTHORIZED NOT_LOGGED_IN", "200 OK", "200 OK {c} PAID PENDING",
               "200 OK {c}", "500 SERVER_ERROR", "409 CONFLICT PENDING PENDING PENDING", "200 OK 1 2 PENDING x", "201 OK {c} PENDING 5"]
KEEP_WAITING = ["200 OK {c} PENDING 5000", "200 OK {c} PENDING", "200 OK {c} PENDING 1 2 3", "200 OK ORD0001 PENDING 5000", "200 OK x PENDING"]


@group("basic")
def test_wait_stops_on_non_pending(ctx):
    """WAIT dừng ngay khi phản hồi không phải '200 OK ... PENDING ...' (PAID, FAILED, CANCELLED, mọi lỗi): in đúng dòng đó, không hỏi thêm"""
    cli, conn = begin(ctx)
    shown = []
    for i, tpl in enumerate(STOP_FINALS):
        code = f"ORD{i + 1:04d}"
        final = tpl.format(c=code)
        ask_status(cli, conn, code=code, n=5)
        conn.send(final + "\n")
        shown.append(final)
        try:
            cli.expect_stdout(text(shown), timeout=1.0)
        except Fail as f:
            raise Fail(f.verdict, f"phản hồi {final!r} là kết quả cuối, phải in ngay và dừng hỏi: {f.message}")
    conn.expect_silence(1.4)  # đã có kết quả: không hỏi thêm cho bất kỳ mã nào
    exchange(cli, conn, "LIST", [LIST_1], shown)
    cli.close_stdin()
    check_final(cli, shown)


@group("basic")
def test_wait_continues_while_pending(ctx):
    """WAIT vẫn hỏi tiếp khi phản hồi bắt đầu '200 OK' và thành phần thứ 4 là PENDING (kể cả thiếu số tiền, thừa thành phần, mã khác)"""
    cli, conn = begin(ctx)
    shown = []
    for i, tpl in enumerate(KEEP_WAITING):
        code = f"ORD{i + 1:04d}"
        still = tpl.format(c=code)
        ask_status(cli, conn, code=code, n=4)
        try:
            pending_then_ask(cli, conn, shown, reply=still, code=code)
        except Fail as f:
            raise Fail(f.verdict, f"phản hồi {still!r} vẫn là PENDING, phải hỏi lại sau 1 giây: {f.message}")
        done = f"200 OK {code} PAID 5"
        conn.send(done + "\n")
        shown.append(done)
        cli.expect_stdout(text(shown), timeout=1.0)
    conn.expect_silence(1.3)
    cli.close_stdin()
    check_final(cli, shown)



@group("basic")
def test_wait_n_is_the_number_of_extra_asks(ctx):
    """WAIT ORD0007 1: hỏi tối đa 2 lần (ngay và sau 1 giây); lần thứ hai vẫn PENDING thì in dòng đó và dừng"""
    cli, conn = begin(ctx)
    shown = []
    ask_status(cli, conn, n=1)
    pending_then_ask(cli, conn, shown)
    conn.send(PEND + "\n")
    shown.append(PEND)
    cli.expect_stdout(text(shown), timeout=1.0)
    conn.expect_silence(1.5)
    cli.close_stdin()
    check_final(cli, shown)


@group("basic")
def test_wait_does_not_send_the_wait_line(ctx):
    """Dòng WAIT là lệnh của riêng client: server chỉ nhận STATUS <mã> (đúng mã người dùng gõ), không bao giờ nhận chữ WAIT"""
    cli, conn = begin(ctx)
    shown = []
    for code in ("ORD0001", "ORD0042", "ORD9999"):
        ask_status(cli, conn, code=code, n=2)
        conn.send(f"200 OK {code} PAID 5\n")
        shown.append(f"200 OK {code} PAID 5")
        cli.expect_stdout(text(shown), timeout=1.0)
    cli.close_stdin()
    conn.expect_closed(timeout=1.5)
    check_final(cli, shown)


@group("basic")
def test_wait_waits_for_stdin_order(ctx):
    """stdin có sẵn 'WAIT, LIST, QUIT': LIST chỉ được gửi sau khi WAIT xong, QUIT sau phản hồi LIST"""
    cli, conn = begin(ctx)
    cli.write(f"WAIT {CODE} 3\nLIST\nQUIT\n")
    got(conn, f"STATUS {CODE}")
    shown = []
    pending_then_ask(cli, conn, shown)
    conn.expect_silence(0.3)  # LIST chưa được gửi
    conn.send(PAID + "\n")
    shown.append(PAID)
    got(conn, "LIST", timeout=0.8)
    conn.send(LIST_1 + "\n")
    shown.append(LIST_1)
    got(conn, "QUIT", timeout=0.8)
    conn.send("200 OK\n")
    shown.append("200 OK")
    check_final(cli, shown)
    conn.expect_closed(timeout=1.5)


@group("basic")
def test_two_waits_in_a_row(ctx):
    """Hai lệnh WAIT liên tiếp, mỗi lệnh có đồng hồ riêng và in đúng một dòng"""
    cli, conn = begin(ctx)
    shown = []
    ask_status(cli, conn, "ORD0001", 2)
    pending_then_ask(cli, conn, shown, reply="200 OK ORD0001 PENDING 9", code="ORD0001")
    conn.send("200 OK ORD0001 PAID 9\n")
    shown.append("200 OK ORD0001 PAID 9")
    cli.expect_stdout(text(shown), timeout=1.0)
    ask_status(cli, conn, "ORD0002", 2)
    conn.send("409 CONFLICT ORDER_NOT_FOUND\n")
    shown.append("409 CONFLICT ORDER_NOT_FOUND")
    cli.expect_stdout(text(shown), timeout=1.0)
    ask_status(cli, conn, "ORD0003", 1)
    pending_then_ask(cli, conn, shown, reply="200 OK ORD0003 PENDING 1", code="ORD0003")
    conn.send("200 OK ORD0003 FAILED 1\n")
    shown.append("200 OK ORD0003 FAILED 1")
    cli.close_stdin()
    check_final(cli, shown)


@group("basic")
def test_wait_then_eof_still_completes(ctx):
    """stdin hết dữ liệu ngay sau lệnh WAIT: client vẫn chờ xong kết quả, in rồi mới đóng kết nối"""
    cli, conn = begin(ctx)
    cli.write(f"WAIT {CODE} 4\n")
    cli.close_stdin()
    got(conn, f"STATUS {CODE}")
    shown = []
    pending_then_ask(cli, conn, shown)
    conn.send(PAID + "\n")
    shown.append(PAID)
    conn.expect_closed(timeout=1.5)
    check_final(cli, shown)


@group("basic")
def test_quit_after_wait(ctx):
    """QUIT sau WAIT vẫn thoát đúng"""
    cli, conn = begin(ctx)
    shown = []
    ask_status(cli, conn, n=2)
    conn.send(PAID + "\n")
    shown.append(PAID)
    cli.expect_stdout(text(shown))
    cli.write("QUIT\nLIST\n")
    got(conn, "QUIT")
    conn.send("200 OK\n")
    shown.append("200 OK")
    check_final(cli, shown, timeout=1.5)
    conn.expect_closed(timeout=1.5)


# ------------------------------ biên ------------------------------

@group("edge")
@cases((1, "ORD0000"), (9, "ORD0001"), (10, "ORD0010"), (11, "ORD0100"), (19, "ORD1000"), (20, "ORD9999"), (59, "ORD0007"), (60, "ORD0007"),
       title="WAIT {1} {0}: hợp lệ")
def test_wait_valid_forms(ctx, n, code):
    cli, conn = begin(ctx)
    ask_status(cli, conn, code, n)
    conn.send(f"200 OK {code} PAID 5\n")
    cli.expect_stdout(f"200 OK {code} PAID 5\n", timeout=1.0)
    cli.close_stdin()
    check_final(cli, [f"200 OK {code} PAID 5"])


@group("edge")
@cases("WAIT", "WAIT ORD0007", "WAIT ORD0007 0", "WAIT ORD0007 61", "WAIT ORD0007 99", "WAIT ORD0007 100", "WAIT ORD0007 03", "WAIT ORD0007 00", "WAIT ORD0007 x",
       "WAIT ORD0007 -1", "WAIT ORD0007 +3", "WAIT ORD0007 1.5", "WAIT ORD0007 3x", "WAIT ORD0007x3", "WAIT ORD00073", "WAIT ORD0007 3 x", "WAIT ORD0007 3 ", "WAIT ORD0007  3", "WAIT  ORD0007 3",
       " WAIT ORD0007 3", "WAIT ord0007 3", "WAIT ORD007 3", "WAIT ORD00007 3", "WAIT ORD000x 3", "WAIT X 3", "WAIT ORD0007x 3", "wait ORD0007 3",
       "Wait ORD0007 3", "WAITING ORD0007 3", "XWAIT ORD0007 3", "WAIT ORD0007 1000000", title="{0}: không phải lệnh WAIT, gửi nguyên văn")
def test_wait_lookalikes_are_ordinary(ctx, line):
    cli, conn = begin(ctx)
    shown = []
    exchange(cli, conn, line, ["400 BAD_REQUEST"], shown)
    exchange(cli, conn, "LIST", [LIST_1], shown)
    cli.close_stdin()
    check_final(cli, shown)


@group("edge")
def test_wait_last_line_without_newline(ctx):
    """Dòng WAIT cuối của stdin không có \\n vẫn được hiểu là WAIT"""
    cli, conn = begin(ctx)
    cli.write(f"WAIT {CODE} 2")
    cli.close_stdin()
    got(conn, f"STATUS {CODE}")
    conn.send(PAID + "\n")
    check_final(cli, [PAID])


@group("edge")
def test_last_line_without_newline(ctx):
    """Dòng cuối của stdin không có \\n: vẫn gửi kèm \\n và in phản hồi"""
    cli, conn = begin(ctx)
    cli.write("LIST\nSTATUS " + CODE)
    cli.close_stdin()
    got(conn, "LIST")
    conn.send(LIST_1 + "\n")
    got(conn, "STATUS " + CODE, timeout=1.0)
    conn.send(PEND + "\n")
    check_final(cli, [LIST_1, PEND])


@group("edge")
def test_plain_status_is_not_wait(ctx):
    """Dòng STATUS gõ tay chỉ là lệnh thường: một lần hỏi, một dòng phản hồi, dù là PENDING"""
    cli, conn = begin(ctx)
    shown = []
    exchange(cli, conn, "STATUS " + CODE, [PEND], shown)
    conn.expect_silence(1.4)
    cli.close_stdin()
    check_final(cli, shown)


@group("edge")
def test_long_lines(ctx):
    """Dòng phản hồi dài 1000 byte; lệnh gõ dài 900 byte vẫn gửi đủ; dòng WAIT có phản hồi dài"""
    cli, conn = begin(ctx)
    shown = []
    exchange(cli, conn, "ORDER " + "9" * 893, ["400 " + "x" * 996], shown)
    ask_status(cli, conn, n=2)
    conn.send("409 " + "y" * 996 + "\n")
    shown.append("409 " + "y" * 996)
    cli.expect_stdout(text(shown), timeout=1.0)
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


# ------------------------------ luồng byte ------------------------------

@group("stream")
def test_response_byte_by_byte(ctx):
    """Mọi phản hồi (kể cả dòng PENDING trong lúc WAIT) đến từng byte một"""
    cli, conn = begin(ctx)
    shown = []
    cli.write("LIST\n")
    got(conn, "LIST")
    conn.send_slowly(LIST_1 + "\n", chunk=1, delay=0.003)
    shown.append(LIST_1)
    cli.expect_stdout(text(shown), timeout=2.0)
    ask_status(cli, conn, n=3)
    t = time.monotonic()
    conn.send_slowly(PEND + "\n", chunk=1, delay=0.003)
    got(conn, f"STATUS {CODE}", timeout=MAX_GAP)
    if time.monotonic() - t < MIN_GAP:
        raise Fail(WA, "client hỏi lại quá sớm")
    conn.send_slowly(PAID + "\n", chunk=1, delay=0.003)
    shown.append(PAID)
    cli.expect_stdout(text(shown), timeout=2.0)
    cli.close_stdin()
    check_final(cli, shown)


@group("stream")
def test_response_split_at_worst_places(ctx):
    """Dòng phản hồi bị cắt ngay sau ký tự đầu, giữa dòng và ngay trước '\\n'; client chưa được hỏi lại / gửi lệnh sau khi chưa đủ dòng"""
    cli, conn = begin(ctx)
    cli.write(f"WAIT {CODE} 2\nLIST\n")
    got(conn, f"STATUS {CODE}")
    rep = PAID + "\n"
    prev = 0
    for k in (1, len(rep) // 2, len(rep) - 1):
        conn.send(rep[prev:k])
        prev = k
        time.sleep(0.1)
        conn.expect_silence(0.05)
    conn.send(rep[prev:])
    got(conn, "LIST", timeout=1.0)
    conn.send(LIST_1 + "\n")
    cli.close_stdin()
    check_final(cli, [PAID, LIST_1])


@group("stream")
@timeout(12)
def test_random_chunks_session(ctx):
    """Phiên 60 lệnh ngẫu nhiên, phản hồi (theo mô hình cổng thanh toán) cắt mảnh ngẫu nhiên 1–9 byte"""
    rng = ctx.rng
    m, st = P.Model(), {}
    cli, conn = begin(ctx)
    shown = []
    n = 0
    while n < 60:
        cmd = P.random_line(rng)
        if cmd == "QUIT" or cmd.startswith("WAIT"):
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


# ------------------------------ server xấu ------------------------------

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
    conn.send("200 OK ORD0007:PEND")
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
    """Server đóng khi người dùng chưa gõ gì; lệnh gõ sau đó (kể cả WAIT) không làm client treo; thoát mã 0"""
    cli, conn = begin(ctx)
    shown = []
    exchange(cli, conn, "LIST", [LIST_1], shown)
    conn.close()
    time.sleep(0.2)
    cli.write(f"LIST\nWAIT {CODE} 3\n")
    check_final(cli, shown, timeout=2.0)


@group("robust")
def test_server_closes_during_wait_before_reply(ctx):
    """Server đóng khi client vừa gửi STATUS (chưa có phản hồi nào của WAIT): không in gì, thoát mã 0, không treo"""
    cli, conn = begin(ctx)
    ask_status(cli, conn, n=5)
    conn.close()
    check_final(cli, [], timeout=2.0)


@group("robust")
def test_server_closes_during_wait_after_pending(ctx):
    """Server đóng sau một phản hồi PENDING (lúc client đang ngủ): không in gì cho lệnh WAIT đó, thoát mã 0 không đợi hết giờ"""
    cli, conn = begin(ctx)
    ask_status(cli, conn, n=30)
    conn.send(PEND + "\n")
    time.sleep(0.2)
    conn.close()
    check_final(cli, [], timeout=3.0)


@group("robust")
def test_wait_does_not_busy_loop(ctx):
    """Giữa hai lần hỏi client ngủ thật (không vòng lặp bận): trong 0,6 giây sau phản hồi PENDING server không nhận thêm byte nào"""
    cli, conn = begin(ctx)
    ask_status(cli, conn, n=3)
    conn.send(PEND + "\n")
    conn.expect_silence(0.6)
    got(conn, f"STATUS {CODE}", timeout=1.5)
    conn.send(PAID + "\n")
    cli.close_stdin()
    check_final(cli, [PAID])


# ------------------------------ khối lượng ------------------------------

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


@group("stress")
@timeout(20)
def test_many_instant_waits(ctx):
    """100 lệnh WAIT liên tiếp, mỗi lệnh có kết quả ngay ở lần hỏi đầu (xen kẽ lệnh thường): không ngủ thừa"""
    cli, conn = begin(ctx)
    shown = []
    cmds = []
    for i in range(100):
        code = f"ORD{i + 1:04d}"
        cmds.append((f"WAIT {code} {1 + i % 60}", f"STATUS {code}", f"200 OK {code} " + ("PAID" if i % 2 else "FAILED") + f" {i + 1}"))
        cmds.append(("LIST", "LIST", LIST_1))
    cli.write("".join(c + "\n" for c, _, _ in cmds))
    t = time.monotonic()
    for _, sent, rep in cmds:
        got(conn, sent, timeout=3.0)
        conn.send(rep + "\n")
        shown.append(rep)
    if time.monotonic() - t > 8:
        raise Fail(WA, "client ngủ thừa giữa các lệnh WAIT đã có kết quả")
    cli.close_stdin()
    check_final(cli, shown, timeout=5.0)
