# Thiết kế: docs/TEST-DESIGN.md. Bộ chấm đóng vai server kho vé (giao thức của thread-stock), kiểm tra từng byte client gửi.
#
# Kỹ thuật thiết kế test:
#   - Phân lớp tương đương + giá trị biên trên cặp (S = số vé trong kho, k = vé mỗi đơn): S=0, S<k, S=k, chia hết, dư, k=1, k=9999, S=100000.
#   - Phân lớp tương đương + biên cho tham số dòng lệnh k (0, 00, 10000, -1, +5, 5x, 1.5, 0x10, rỗng, 007) và số tham số.
#   - Máy trạng thái của giao thức: BUY* -> LEFT -> MINE -> QUIT; mỗi trạng thái có test "trả lời hỏng" và "mất kết nối".
#   - Luồng TCP: trả lời cắt vụn / từng byte / chậm. Dòng dài hơn bộ đệm.
#   - So với mô hình (Python) trên cặp (S, k) ngẫu nhiên; mutation testing trong mutants.yaml.
import socket
import select
import time

from njlib import Fail, WA, cases, group, sample, timeout

SHOW = ("ORDER", "DONE", "MISMATCH")


def launch(ctx, k):
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port, k)
    return cli, srv.accept(timeout=3.0)


def shown(cli):
    """Các dòng stdout mà bộ chấm xét (stderr trộn chung nên bỏ các dòng khác)."""
    return [ln for ln in cli.stdout().splitlines() if ln.startswith(SHOW)]


def order_lines(S, k):
    o = S // k
    return [f"ORDER {i}: +{k} LEFT {S - i * k}" for i in range(1, o + 1)]


def expected_ok(S, k):
    o = S // k
    return order_lines(S, k) + [f"DONE orders={o} tickets={o * k} left={S - o * k}"]


def check(cli, code, lines, why=""):
    got = cli.wait(timeout=4)
    if got != code:
        raise Fail(WA, f"client phải thoát mã {code}{why}, nhận được {got}")
    out = shown(cli)
    if out != lines:
        raise Fail(WA, "các dòng ORDER/DONE/MISMATCH sai.\nmong đợi: " + repr(lines[-6:]) + f" ({len(lines)} dòng)\nnhận được: "
                   + repr(out[-6:]) + f" ({len(out)} dòng)")


def plain(conn, text):
    conn.send_line(text)


def serve(conn, S, k, say=plain, mine_lie=0, bye="BYE", quiet=0.0, bye_delay=0.0):
    """Server kho vé giả đúng đặc tả. Đòi client gửi ĐÚNG lệnh theo thứ tự BUY k ... LEFT, MINE, QUIT."""
    left, bought, phase = S, 0, "buy"
    while True:
        want = {"buy": f"BUY {k}", "left": "LEFT", "mine": "MINE", "quit": "QUIT"}[phase]
        line = conn.recv_line(timeout=3.0, expecting=want)
        if line != want:
            raise Fail(WA, f"client gửi {line!r}, mong đợi {want!r} (sau {bought // k if k else 0} đơn thành công)")
        if quiet:
            conn.expect_silence(quiet)  # client không được gửi trước khi nhận đủ trả lời (pipelining)
        if phase == "buy":
            if left >= k:
                left -= k
                bought += k
                say(conn, f"OK {left}")
            else:
                say(conn, "SOLDOUT")
                phase = "left"
        elif phase == "left":
            say(conn, f"LEFT {left}")
            phase = "mine"
        elif phase == "mine":
            say(conn, f"MINE {bought + mine_lie}")
            phase = "quit"
        else:
            if bye_delay:
                time.sleep(bye_delay)
            say(conn, bye)
            conn.close()
            return


def play(ctx, k, steps, end="close", arg=None, silence=False):
    """Kịch bản viết tay: mỗi bước (lệnh mong đợi, trả lời). Trả lời None = dừng ở đây rồi đóng ('close') hoặc RST ('reset')."""
    cli, conn = launch(ctx, k if arg is None else arg)
    for want, reply in steps:
        conn.expect_line(want, timeout=3.0)
        if reply is None:
            break
        conn.send_line(reply)
    if silence:
        conn.expect_silence(0.2)  # sau trả lời hỏng client không được gửi thêm lệnh nào
    if end == "reset":
        conn.reset()
    else:
        conn.close()
    return cli, conn


def run_ok(ctx, S, k, arg=None, **kw):
    cli, conn = launch(ctx, k if arg is None else arg)
    serve(conn, S, k, **kw)
    check(cli, 0, expected_ok(S, k))


# ============================== sample ==============================

@sample
def test_example(ctx):
    """Kho 10 vé, mỗi đơn 3 vé: 3 đơn thành công, còn 1 vé"""
    run_ok(ctx, 10, 3)


@sample
def test_empty_store(ctx):
    """Kho 0 vé: SOLDOUT ngay, 0 đơn, vẫn hỏi LEFT/MINE rồi QUIT"""
    run_ok(ctx, 0, 1)


# ============================== basic: lớp tương đương của (S, k) ==============================

@group("basic")
@cases((9, 3), (10, 3), (5, 9), (7, 7), (1, 1), (6, 1), (100, 10), title="Kho {0} vé, mỗi đơn {1} vé")
def test_store_k(ctx, S, k):
    """Lớp (S, k): chia hết / dư / S<k / S=k"""
    run_ok(ctx, S, k)


@group("basic")
def test_lockstep(ctx):
    """Mỗi lệnh chỉ gửi sau khi đã nhận đủ trả lời của lệnh trước (không pipelining)"""
    run_ok(ctx, 9, 3, quiet=0.06)


@group("basic")
def test_waits_for_bye(ctx):
    """Gửi QUIT xong phải chờ BYE rồi mới thoát (không thoát ngay)"""
    cli, conn = launch(ctx, 3)
    serve_steps = [("BUY 3", "SOLDOUT"), ("LEFT", "LEFT 2"), ("MINE", "MINE 0"), ("QUIT", None)]
    for want, reply in serve_steps:
        conn.expect_line(want, timeout=3.0)
        if reply:
            conn.send_line(reply)
    time.sleep(0.3)
    if cli.proc.poll() is not None:
        raise Fail(WA, "client đã thoát trước khi nhận BYE")
    conn.send_line("BYE")
    conn.close()
    check(cli, 0, ["DONE orders=0 tickets=0 left=2"])


@group("basic")
def test_order_printed_immediately(ctx):
    """Dòng ORDER hiện ra ngay sau đơn thành công, không đợi tới khi kết thúc"""
    cli, conn = launch(ctx, 3)
    conn.expect_line("BUY 3")
    conn.send_line("OK 6")
    cli.expect_stdout("ORDER 1: +3 LEFT 6\n", timeout=1.0)
    for want, reply in [("BUY 3", "OK 3"), ("BUY 3", "OK 0"), ("BUY 3", "SOLDOUT"), ("LEFT", "LEFT 0"), ("MINE", "MINE 9"), ("QUIT", "BYE")]:
        conn.expect_line(want)
        conn.send_line(reply)
    conn.close()
    check(cli, 0, expected_ok(9, 3))


@group("basic")
def test_left_comes_from_left_reply(ctx):
    """'left=' trong DONE lấy từ trả lời LEFT (S<k thì chưa từng có dòng OK nào)"""
    run_ok(ctx, 5, 9)
    cli, conn = launch(ctx, 4)
    for want, reply in [("BUY 4", "SOLDOUT"), ("LEFT", "LEFT 777"), ("MINE", "MINE 0"), ("QUIT", "BYE")]:
        conn.expect_line(want)
        conn.send_line(reply)
    conn.close()
    check(cli, 0, ["DONE orders=0 tickets=0 left=777"])


# ============================== edge: biên của S, k, số trong trả lời ==============================

@group("edge")
@cases((0, 1), (0, 9999), (9998, 9999), (9999, 9999), (10000, 9999), (100000, 9999), (1, 9999), (99999, 100), (100000, 3),
       title="Biên: kho {0} vé, mỗi đơn {1} vé")
def test_boundary_sk(ctx, S, k):
    """Biên S = k-1 / k / k+1, k = 9999, S = 100000"""
    run_ok(ctx, S, k)


@group("edge")
@cases(("007", 7, 30), ("0001", 1, 3), ("0009", 9, 20), ("9999", 9999, 20000), title="Tham số k = {0!r}: gửi BUY {1}")
def test_leading_zeros(ctx, arg, k, S):
    """Số 0 đứng đầu hợp lệ nhưng phải gửi dạng chuẩn (BUY 7, không phải BUY 007)"""
    run_ok(ctx, S, k, arg=arg)


@group("edge")
def test_big_numbers(ctx):
    """Trả lời có số 9 chữ số (tối đa cho phép) vẫn nhận"""
    steps = [("BUY 3", "OK 123456789"), ("BUY 3", "SOLDOUT"), ("LEFT", "LEFT 999999999"), ("MINE", "MINE 3"), ("QUIT", "BYE")]
    cli, conn = play(ctx, 3, steps)
    check(cli, 0, ["ORDER 1: +3 LEFT 123456789", "DONE orders=1 tickets=3 left=999999999"])


def assert_no_connect(ctx, srv, cli, code_wanted=1):
    got = cli.wait(timeout=3)
    if got != code_wanted:
        raise Fail(WA, f"client phải thoát mã {code_wanted}, nhận được {got}")
    r, _, _ = select.select([srv.sock], [], [], 0.2)
    if r:
        raise Fail(WA, "client đã kết nối tới server dù tham số sai: phải kiểm tra tham số TRƯỚC khi connect")
    if shown(cli):
        raise Fail(WA, f"không được in ORDER/DONE/MISMATCH khi tham số sai, nhận {shown(cli)!r}")


@group("edge")
@cases(("0",), ("00",), ("10000",), ("-1",), ("+5",), ("5x",), ("1.5",), ("0x10",), ("",), (" 5",), ("5 ",), ("abc",), ("99999",), ("00001",),
       title="Tham số k sai: {0!r}")
def test_bad_k(ctx, arg):
    """k ngoài 1..9999 hoặc không phải 1-4 chữ số: stderr, mã 1, chưa connect"""
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port, arg)
    assert_no_connect(ctx, srv, cli)


@group("edge")
@cases((0,), (2,), title="Số tham số sai ({0} tham số thay vì 3)")
def test_bad_argc(ctx, extra):
    """Thiếu hoặc thừa tham số: mã 1, chưa connect"""
    srv = ctx.mock_server()
    if extra == 0:
        cli = ctx.run_client("127.0.0.1", srv.port)
    else:
        cli = ctx.run_client("127.0.0.1", srv.port, "3", "5")
    assert_no_connect(ctx, srv, cli)


@group("edge")
def test_connection_refused(ctx):
    """Server không mở cổng: mã 1, không in ORDER/DONE"""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    cli = ctx.run_client("127.0.0.1", port, 3)
    got = cli.wait(timeout=3)
    if got != 1:
        raise Fail(WA, f"client phải thoát mã 1 khi không kết nối được, nhận được {got}")
    if shown(cli):
        raise Fail(WA, "không được in ORDER/DONE khi không kết nối được")


# ============================== stream: trả lời cắt vụn / chậm ==============================

@group("stream")
def test_reply_bytewise(ctx):
    """Mọi trả lời đến từng byte một"""
    run_ok(ctx, 10, 3, say=lambda c, t: c.send_slowly(t + "\n", chunk=1, delay=0.003))


@group("stream")
def test_reply_random_chunks(ctx):
    """Trả lời cắt thành mảnh 1-3 byte ngẫu nhiên"""
    rng = ctx.rng
    run_ok(ctx, 40, 4, say=lambda c, t: c.send_chunks(t + "\n", rng, 1, 3, 0.002))


@group("stream")
def test_newline_arrives_late(ctx):
    """Số tới trước, '\\n' tới sau 120 ms: chưa thấy '\\n' thì chưa phải một dòng đủ"""
    def say(c, t):
        c.send(t)
        time.sleep(0.12)
        c.send("\n")
    run_ok(ctx, 6, 2, say=say)


@group("stream")
def test_split_inside_number(ctx):
    """Số vé bị cắt đôi ('OK 1' rồi '00'): client phải ghép lại thành OK 100"""
    def say(c, t):
        cut = len(t) - 1 if t.startswith("OK") else len(t)
        c.send(t[:cut])
        time.sleep(0.05)
        c.send(t[cut:] + "\n")
    run_ok(ctx, 300, 100, say=say)


@group("stream")
def test_slow_server(ctx):
    """Server nghĩ 400 ms trước mỗi trả lời: client chờ chứ không bỏ cuộc"""
    cli, conn = launch(ctx, 2)
    for want, reply in [("BUY 2", "OK 0"), ("BUY 2", "SOLDOUT"), ("LEFT", "LEFT 0"), ("MINE", "MINE 2"), ("QUIT", "BYE")]:
        conn.expect_line(want, timeout=3.0)
        time.sleep(0.4)
        conn.send_line(reply)
    conn.close()
    check(cli, 0, expected_ok(2, 2))


# ============================== robust: trả lời hỏng, mất kết nối ==============================

BAD_BUY = ["ERR", "ok 5", "OK", "OK ", "OK  5", "OK 5 6", "OK -5", "OK +5", "OK 5x", "OK 1234567890", "SOLDOUT!", "soldout", "", "LEFT 5",
           " OK 5", "OK 5\r", "SOLDOUT\r", "OK 0x5"]


@group("robust")
@cases(*[(r,) for r in BAD_BUY], title="BUY nhận trả lời hỏng: {0!r}")
def test_bad_buy_reply(ctx, reply):
    """Trả lời của BUY không đúng khuôn: mã 2, không gửi thêm lệnh, không in gì"""
    cli, conn = play(ctx, 3, [("BUY 3", reply)], silence=True)
    check(cli, 2, [])


@group("robust")
@cases(("LEFT",), ("LEFT ",), ("LEFT x", ), ("LEFT -1",), ("LEFT 3 3",), ("OK 5",), ("MINE 3",), ("left 3",), ("LEFT 1234567890",), ("ERR",),
       title="LEFT nhận trả lời hỏng: {0!r}")
def test_bad_left_reply(ctx, reply):
    """Trả lời của LEFT hỏng: mã 2, không gửi MINE/QUIT, không in DONE"""
    cli, conn = play(ctx, 1, [("BUY 1", "SOLDOUT"), ("LEFT", reply)], silence=True)
    check(cli, 2, [])


@group("robust")
@cases(("MINE",), ("MINE x",), ("MINE 3x",), ("LEFT 3",), ("OK",), ("mine 0",), title="MINE nhận trả lời hỏng: {0!r}")
def test_bad_mine_reply(ctx, reply):
    """Trả lời của MINE hỏng: mã 2, không gửi QUIT, không in DONE"""
    cli, conn = play(ctx, 1, [("BUY 1", "SOLDOUT"), ("LEFT", "LEFT 0"), ("MINE", reply)], silence=True)
    check(cli, 2, [])


@group("robust")
@cases(("ERR",), ("bye",), ("BYE!",), ("OK",), ("",), ("BYE BYE",), title="QUIT nhận trả lời hỏng: {0!r}")
def test_bad_bye_reply(ctx, reply):
    """Sau QUIT mà không phải đúng 'BYE': mã 2, không in DONE"""
    cli, conn = play(ctx, 1, [("BUY 1", "SOLDOUT"), ("LEFT", "LEFT 0"), ("MINE", "MINE 0"), ("QUIT", reply)])
    check(cli, 2, [])


FULL = [("BUY 5", "OK 5"), ("BUY 5", "OK 0"), ("BUY 5", "SOLDOUT"), ("LEFT", "LEFT 0"), ("MINE", "MINE 10"), ("QUIT", "BYE")]


@group("robust")
@cases((0, "close"), (0, "reset"), (3, "close"), (4, "reset"), (5, "close"), (5, "reset"), title="Server {1} khi client chờ trả lời của lệnh thứ {0}")
def test_connection_lost(ctx, idx, mode):
    """Mất kết nối khi đang chờ trả lời (BUY đầu, LEFT, MINE, QUIT): mã 2, không treo"""
    cli, conn = play(ctx, 5, FULL[:idx] + [(FULL[idx][0], None)], end=mode)
    check(cli, 2, order_lines(10, 5) if idx >= 2 else [])


@group("robust")
def test_lost_after_two_orders(ctx):
    """Server đóng giữa chừng sau 2 đơn: hai dòng ORDER đã in vẫn còn, mã 2"""
    cli, conn = play(ctx, 5, [("BUY 5", "OK 15"), ("BUY 5", "OK 10"), ("BUY 5", None)])
    check(cli, 2, ["ORDER 1: +5 LEFT 15", "ORDER 2: +5 LEFT 10"])


@group("robust")
def test_long_reply_no_overflow(ctx):
    """Trả lời dài 4000 byte (không phải 'OK n'): client không tràn bộ đệm, thoát mã 2"""
    cli, conn = launch(ctx, 3)
    conn.expect_line("BUY 3")
    conn.send("OK " + "1" * 4000 + "\n")
    check(cli, 2, [])


@group("robust")
def test_long_reply_without_newline(ctx):
    """Trả lời dài 5000 byte và không bao giờ có '\\n': mã 2 (không treo, không crash)"""
    cli, conn = launch(ctx, 3)
    conn.expect_line("BUY 3")
    try:
        conn.send("A" * 5000)
    except Fail:
        pass
    check(cli, 2, [])


@group("robust")
@cases((1,), (-1,), (5,), title="MINE lệch {0:+d} so với số vé client đếm")
def test_mismatch(ctx, lie):
    """MINE khác tickets = orders × k: in MISMATCH, mã 3, không in DONE"""
    cli, conn = launch(ctx, 4)
    serve(conn, 12, 4, mine_lie=lie)
    check(cli, 3, order_lines(12, 4) + [f"MISMATCH mine={12 + lie} expected=12"])


@group("robust")
def test_mismatch_empty_store(ctx):
    """Kho 0 vé mà server khai MINE 5: MISMATCH mine=5 expected=0"""
    cli, conn = launch(ctx, 2)
    serve(conn, 0, 2, mine_lie=5)
    check(cli, 3, ["MISMATCH mine=5 expected=0"])


# ============================== regression / stress ==============================

@group("regression")
def test_tickets_from_orders_not_left(ctx):
    """tickets = số đơn × k do CLIENT đếm: server khai LEFT sai thì DONE vẫn dùng LEFT của server, MINE vẫn so với số đếm"""
    cli, conn = launch(ctx, 7)
    for want, reply in [("BUY 7", "OK 3"), ("BUY 7", "OK 2"), ("BUY 7", "SOLDOUT"), ("LEFT", "LEFT 55"), ("MINE", "MINE 14"), ("QUIT", "BYE")]:
        conn.expect_line(want)
        conn.send_line(reply)
    conn.close()
    check(cli, 0, ["ORDER 1: +7 LEFT 3", "ORDER 2: +7 LEFT 2", "DONE orders=2 tickets=14 left=55"])


@group("stress")
@timeout(25)
def test_many_orders(ctx):
    """4000 đơn k=1 liên tiếp (mỗi lượt gửi-nhận phải nhanh, không rò rỉ)"""
    run_ok(ctx, 4000, 1)


@group("stress")
@timeout(25)
def test_random_vs_model(ctx):
    """18 cặp (S, k) ngẫu nhiên, trả lời cắt vụn ngẫu nhiên: so với mô hình"""
    rng = ctx.rng
    ks = [1, 2, 3, 7, 10, 99, 100, 250, 9999]
    for i in range(18):
        S, k = rng.randint(0, 320), rng.choice(ks)
        cli, conn = launch(ctx, k)
        style = rng.randint(0, 2)
        say = plain if style == 0 else (lambda c, t: c.send_chunks(t + "\n", rng, 1, 4, 0.001))
        serve(conn, S, k, say=say)
        check(cli, 0, expected_ok(S, k), f" (S={S}, k={k}, vòng {i})")
