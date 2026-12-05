# Thiết kế: docs/TEST-DESIGN.md. Bài "kiểm tra rồi mới trừ" trên kho dùng chung (check-then-act).
import threading
import time

from njlib import BLOCKED, WA, Fail, args, cases, group, sample, timeout


def conn(ctx, name=None):
    return ctx.connect(name=name)


def ask(c, line, want):
    c.send_line(line)
    c.expect_line(want)


def parse_ok(line):
    """'OK n' -> n; 'SOLDOUT' -> None; khác -> Fail."""
    if line == "SOLDOUT":
        return None
    if line.startswith("OK ") and line[3:].isdigit() and str(int(line[3:])) == line[3:]:
        return int(line[3:])
    raise Fail(WA, f"mong đợi 'OK <số>' hoặc 'SOLDOUT', nhận được {line!r}")


def left_of(c):
    c.send_line("LEFT")
    line = c.recv_line(timeout=3.0)
    if not line.startswith("LEFT ") or not line[5:].isdigit():
        raise Fail(WA, f"mong đợi 'LEFT <số>', nhận được {line!r}")
    return int(line[5:])


class Model:
    """Mô hình tham chiếu cho MỘT kết nối nói chuyện với kho (dùng khi chỉ có một client)."""

    def __init__(self, stock):
        self.stock = stock
        self.mine = 0

    def feed(self, line):
        if line == "LEFT":
            return f"LEFT {self.stock}"
        if line == "MINE":
            return f"MINE {self.mine}"
        if line.startswith("BUY ") and line[4:].isascii() and line[4:].isdigit() and 1 <= len(line[4:]) <= 4 and int(line[4:]) >= 1:
            k = int(line[4:])
            if self.stock >= k:
                self.stock -= k
                self.mine += k
                return f"OK {self.stock}"
            return "SOLDOUT"
        return "ERR"


def blast(clients, cmds_per_client, timeout=10.0):
    """Gửi lệnh của mọi client gần như đồng thời, rồi đọc phản hồi từng client."""
    for c, cmds in zip(clients, cmds_per_client):
        c.send("".join(cmd + "\n" for cmd in cmds))
    return [[c.recv_line(timeout=timeout) for _ in cmds] for c, cmds in zip(clients, cmds_per_client)]


def check_stock_history(S, cmds_per_client, replies_per_client, final_left):
    """Mọi lệnh OK phải xếp được thành MỘT dãy tuần tự hợp lệ: trừ dần từ S, không bán lố, không trùng số còn lại."""
    oks, soldouts = [], []
    for ci, (cmds, replies) in enumerate(zip(cmds_per_client, replies_per_client)):
        last = None
        for cmd, rep in zip(cmds, replies):
            k = int(cmd.split()[1])
            left = parse_ok(rep)
            if left is None:
                soldouts.append(k)
                continue
            if last is not None and left >= last:
                raise Fail(WA, f"client {ci + 1}: các số còn lại không giảm dần ({last} rồi {left})")
            last = left
            oks.append((left, k))
    if len({left for left, _ in oks}) != len(oks):
        raise Fail(WA, "có hai lệnh OK trả về cùng một số vé còn lại: hai luồng đã chen nhau (kiểm tra và trừ kho phải nằm trong một vùng khóa)")
    cur = S
    for left, k in sorted(oks, key=lambda x: -x[0]):
        if left < 0 or cur - k != left:
            raise Fail(WA, f"dãy bán vé không nhất quán: kho {cur}, bán {k}, lẽ ra còn {cur - k} nhưng server báo {left} "
                           f"(bán lố hoặc báo số của lệnh khác?)")
        cur = left
    if final_left != cur:
        raise Fail(WA, f"sau khi bán xong, LEFT trả về {final_left}, mong đợi {cur} (S - tổng vé đã bán)")
    for k in soldouts:
        if cur >= k:
            raise Fail(WA, f"có lệnh BUY {k} bị SOLDOUT nhưng cuối cùng kho vẫn còn {cur} vé (≥ {k})")
    return len(oks)


# ---------------- sample ----------------

@sample
@args("{port}", "5")
def test_buy_left_mine_quit(ctx):
    """BUY, LEFT, MINE và QUIT cơ bản (S = 5)"""
    c = conn(ctx)
    for cmd, want in [("LEFT", "LEFT 5"), ("MINE", "MINE 0"), ("BUY 2", "OK 3"), ("LEFT", "LEFT 3"),
                      ("MINE", "MINE 2"), ("BUY 3", "OK 0")]:
        ask(c, cmd, want)
    c.send_line("QUIT")
    c.expect_line("BYE")
    c.expect_closed()


@sample
@args("{port}", "3")
def test_soldout_two_clients(ctx):
    """Hai client chung một kho 3 vé: A mua 2, B mua 1; hết thì SOLDOUT"""
    a, b = conn(ctx, "A"), conn(ctx, "B")
    ask(a, "BUY 2", "OK 1")
    ask(a, "BUY 2", "SOLDOUT")
    ask(b, "LEFT", "LEFT 1")
    ask(b, "BUY 1", "OK 0")
    ask(b, "BUY 1", "SOLDOUT")
    ask(a, "MINE", "MINE 2")
    ask(b, "MINE", "MINE 1")


# ---------------- basic ----------------

@group("basic")
@cases("buy 1", "BUY  1", "BUY 1 ", "BUY", "BUY ", "BUY1", "LEFT ", "left", " LEFT", "MINE x", "mine", "QUIT now", "quit",
       "HELLO", "", " ", "\t", "OK 5", "LEFT 100", "BUY 1 1", "BUY\t1",
       title="Không phải lệnh: {0!r} → ERR, kho không đổi")
def test_not_a_command(ctx, line):
    c = conn(ctx)
    c.send_line(line)
    c.expect_line("ERR")
    ask(c, "LEFT", "LEFT 100")
    ask(c, "MINE", "MINE 0")


@group("basic")
@args("{port}", "100000")
@cases("0", "00", "0000", "10000", "99999", "100000", "-1", "-0", "+5", "5x", "x5", "1.5", "1e2", "0x10", " 5", "5 ", "5\t",
       "5\x01", "007x", "1 2",
       title="BUY với số lượng không hợp lệ {0!r} → ERR, kho không đổi")
def test_bad_quantity(ctx, qty):
    c = conn(ctx)
    c.send_line("BUY " + qty)
    c.expect_line("ERR")
    ask(c, "LEFT", "LEFT 100000")
    ask(c, "MINE", "MINE 0")


@group("basic")
@args("{port}", "100000")
@cases(("7", 7), ("007", 7), ("0001", 1), ("0010", 10), ("0100", 100), ("1000", 1000), ("9999", 9999), ("0099", 99),
       title="Số lượng hợp lệ {0!r} = {1}")
def test_valid_quantity(ctx, qty, k):
    c = conn(ctx)
    ask(c, "BUY " + qty, f"OK {100000 - k}")
    ask(c, "MINE", f"MINE {k}")
    ask(c, "LEFT", f"LEFT {100000 - k}")


@group("basic")
@args("{port}", "50")
def test_left_and_mine_after_buys(ctx):
    """Mua 3 rồi 4 vé (S = 50): LEFT 43, MINE 7; mỗi OK báo số còn lại sau khi trừ"""
    c = conn(ctx)
    ask(c, "BUY 3", "OK 47")
    ask(c, "BUY 4", "OK 43")
    ask(c, "LEFT", "LEFT 43")
    ask(c, "MINE", "MINE 7")


@group("basic")
@args("{port}", "20")
def test_stock_shared_across_connections(ctx):
    """Kho dùng chung: A mua 5 rồi thoát, B (kết nối mới) thấy còn 15 và MINE bắt đầu từ 0"""
    a = conn(ctx, "A")
    ask(a, "BUY 5", "OK 15")
    a.send_line("QUIT")
    a.expect_line("BYE")
    a.expect_closed()
    b = conn(ctx, "B")
    ask(b, "LEFT", "LEFT 15")
    ask(b, "MINE", "MINE 0")
    ask(b, "BUY 5", "OK 10")
    c = conn(ctx, "C")
    ask(c, "LEFT", "LEFT 10")


@group("basic")
@args("{port}", "30")
def test_mine_is_per_client(ctx):
    """MINE tính riêng từng kết nối, mua xen kẽ hai client"""
    a, b = conn(ctx, "A"), conn(ctx, "B")
    ask(a, "BUY 3", "OK 27")
    ask(b, "BUY 2", "OK 25")
    ask(a, "BUY 1", "OK 24")
    ask(b, "MINE", "MINE 2")
    ask(a, "MINE", "MINE 4")
    ask(b, "BUY 10", "OK 14")
    ask(a, "MINE", "MINE 4")
    ask(b, "MINE", "MINE 12")


@group("basic")
@args("{port}", "4")
def test_soldout_keeps_stock(ctx):
    """SOLDOUT không đổi kho và không tính vào MINE"""
    c = conn(ctx)
    ask(c, "BUY 5", "SOLDOUT")
    ask(c, "LEFT", "LEFT 4")
    ask(c, "MINE", "MINE 0")
    ask(c, "BUY 4", "OK 0")
    ask(c, "BUY 1", "SOLDOUT")
    ask(c, "MINE", "MINE 4")


@group("basic")
def test_quit_closes_connection(ctx):
    """QUIT: trả BYE rồi server đóng; kết nối khác vẫn dùng được"""
    a, b = conn(ctx, "A"), conn(ctx, "B")
    a.send_line("QUIT")
    a.expect_line("BYE")
    a.expect_closed()
    ask(b, "LEFT", "LEFT 100")


# ---------------- edge ----------------

@group("edge")
@args("{port}", "0")
def test_empty_stock(ctx):
    """S = 0: mọi BUY đều SOLDOUT"""
    c = conn(ctx)
    for cmd, want in [("LEFT", "LEFT 0"), ("BUY 1", "SOLDOUT"), ("BUY 9999", "SOLDOUT"), ("MINE", "MINE 0"), ("LEFT", "LEFT 0")]:
        ask(c, cmd, want)


@group("edge")
@args("{port}", "1")
def test_last_ticket_goes_to_first(ctx):
    """S = 1: người mua đầu tiên được OK 0, người sau SOLDOUT"""
    a, b = conn(ctx, "A"), conn(ctx, "B")
    ask(a, "BUY 1", "OK 0")
    ask(b, "BUY 1", "SOLDOUT")
    ask(b, "LEFT", "LEFT 0")


@group("edge")
@args("{port}", "100000")
def test_max_stock(ctx):
    """S = 100000 (lớn nhất): mua 9999 vé mười lần liên tiếp"""
    c = conn(ctx)
    ask(c, "LEFT", "LEFT 100000")
    for i in range(1, 11):
        ask(c, "BUY 9999", f"OK {100000 - 9999 * i}")
    ask(c, "MINE", "MINE 99990")
    ask(c, "BUY 10", "OK 0")
    ask(c, "BUY 1", "SOLDOUT")


@group("edge")
@args("{port}", "9999")
def test_buy_exactly_all(ctx):
    """Mua đúng bằng số vé còn (9999) → OK 0; không được coi là hết"""
    c = conn(ctx)
    ask(c, "BUY 9999", "OK 0")
    ask(c, "LEFT", "LEFT 0")


@group("edge")
@args("{port}", "9998")
def test_buy_one_more_than_stock(ctx):
    """Mua nhiều hơn kho một vé (9999 > 9998) → SOLDOUT, kho giữ nguyên, rồi mua đúng 9998 vẫn được"""
    c = conn(ctx)
    ask(c, "BUY 9999", "SOLDOUT")
    ask(c, "LEFT", "LEFT 9998")
    ask(c, "BUY 9998", "OK 0")


@group("edge")
@args("{port}", "3")
def test_no_partial_sale(ctx):
    """Còn 3 vé, BUY 5 → SOLDOUT và vẫn còn 3 (không bán một phần), rồi BUY 3 → OK 0"""
    c = conn(ctx)
    ask(c, "BUY 5", "SOLDOUT")
    ask(c, "LEFT", "LEFT 3")
    ask(c, "BUY 3", "OK 0")


@group("edge")
@args("{port}", "30")
def test_drain_one_by_one(ctx):
    """30 lần BUY 1 liên tiếp: OK 29 … OK 0, lần 31 là SOLDOUT"""
    c = conn(ctx)
    for i in range(1, 31):
        ask(c, "BUY 1", f"OK {30 - i}")
    ask(c, "BUY 1", "SOLDOUT")
    ask(c, "MINE", "MINE 30")


@group("edge")
def test_long_line_is_err(ctx):
    """Dòng dài 200 byte (tối đa cho phép) không phải lệnh → ERR; kết nối vẫn dùng được"""
    c = conn(ctx)
    ask(c, "x" * 200, "ERR")
    ask(c, "BUY " + "1" * 196, "ERR")
    ask(c, "LEFT", "LEFT 100")


# ---------------- stream ----------------

@group("stream")
def test_byte_by_byte(ctx):
    """Mỗi lệnh đến từng byte một"""
    c = conn(ctx)
    m = Model(100)
    for line in ["BUY 5", "LEFT", "MINE", "BUY 007", "junk", "BUY 0", "LEFT"]:
        c.send_slowly(line + "\n", chunk=1, delay=0.002)
        c.expect_line(m.feed(line))


@group("stream")
def test_random_fragments_vs_model(ctx):
    """120 lệnh ngẫu nhiên cắt thành mảnh 1–7 byte, so với mô hình"""
    rng = ctx.rng
    c = conn(ctx)
    m = Model(100)
    for _ in range(120):
        line = rng.choice(["BUY 1", "BUY 2", "BUY 13", "BUY 0", "LEFT", "MINE", "BUY x", "bad", "BUY 0099", "BUY 10000"])
        c.send_chunks(line + "\n", rng, delay=0.0005)
        c.expect_line(m.feed(line))


@group("stream")
@args("{port}", "100000")
def test_pipelined_burst(ctx):
    """300 lệnh dính nhau trong một lần gửi: trả lời đủ và đúng thứ tự"""
    rng = ctx.rng
    c = conn(ctx)
    m = Model(100000)
    lines = [rng.choice(["BUY 1", "BUY 17", "BUY 3000", "BUY 0", "LEFT", "MINE", "BUY x", "", "bad"]) for _ in range(300)]
    c.send("".join(x + "\n" for x in lines))
    for x in lines:
        c.expect_line(m.feed(x), timeout=3.0)


@group("stream")
@args("{port}", "10")
def test_quit_in_middle_of_batch(ctx):
    """'BUY 1, LEFT, QUIT, BUY 1, LEFT' dính nhau: trả lời 2 lệnh đầu, BYE, đóng và bỏ phần sau"""
    a, b = conn(ctx, "A"), conn(ctx, "B")
    a.send("BUY 1\nLEFT\nQUIT\nBUY 1\nLEFT\n")
    a.expect_line("OK 9")
    a.expect_line("LEFT 9")
    a.expect_line("BYE")
    a.expect_closed()
    time.sleep(0.2)
    ask(b, "LEFT", "LEFT 9")


@group("stream")
def test_crlf_lines(ctx):
    """Lệnh kết thúc bằng \\r\\n: bỏ \\r cuối dòng"""
    c = conn(ctx)
    c.send("BUY 4\r\nLEFT\r\nMINE\r\nQUIT\r\n")
    for want in ["OK 96", "LEFT 96", "MINE 4", "BYE"]:
        c.expect_line(want)
    c.expect_closed()


@group("stream")
@args("{port}", "10")
def test_incomplete_command_is_ignored(ctx):
    """Gửi 'BUY 5' (chưa có \\n) rồi đóng: lệnh không được thực hiện"""
    a = conn(ctx, "A")
    a.send("BUY 5")
    time.sleep(0.2)
    a.close()
    time.sleep(0.2)
    b = conn(ctx, "B")
    ask(b, "LEFT", "LEFT 10")


@group("stream")
def test_command_split_across_clients_buffers(ctx):
    """Hai client cùng gửi dở dòng xen kẽ: mỗi luồng giữ bộ đệm riêng (không dùng chung buffer)"""
    a, b = conn(ctx, "A"), conn(ctx, "B")
    a.send("BU")
    b.send("LE")
    time.sleep(0.05)
    a.send("Y 3\n")
    a.expect_line("OK 97")   # chờ A xong rồi B mới nốt lệnh, để thứ tự phản hồi không phụ thuộc cuộc đua
    b.send("FT\n")
    b.expect_line("LEFT 97")


# ---------------- robust ----------------

@group("robust")
def test_reset_clients_do_not_kill_server(ctx):
    """Client RST khi đang rảnh và khi gửi dở lệnh: server sống, kho không đổi"""
    a = conn(ctx, "A")
    a.reset()
    b = conn(ctx, "B")
    b.send("BUY 9")
    time.sleep(0.2)
    b.reset()
    time.sleep(0.3)
    ctx.expect_alive("sau client RST")
    c = conn(ctx, "C")
    ask(c, "LEFT", "LEFT 100")


@group("robust")
def test_half_close_gets_all_answers(ctx):
    """Client gửi lệnh rồi shutdown chiều gửi: vẫn nhận đủ phản hồi rồi mới bị đóng"""
    c = conn(ctx)
    c.send("BUY 1\nBUY 2\nLEFT\nMINE\n")
    c.shutdown_write()
    for want in ["OK 99", "OK 97", "LEFT 97", "MINE 3"]:
        c.expect_line(want)
    c.expect_closed()


@group("robust")
def test_binary_garbage_line(ctx):
    """Dòng toàn byte lạ (không có 0x00 và \\n) → ERR; sau đó vẫn dùng được"""
    c = conn(ctx)
    c.send(bytes(range(1, 10)) + bytes(range(11, 256)) + b"\n")
    c.expect_line("ERR")
    ask(c, "BUY 1", "OK 99")


@group("robust")
@args("{port}", "50")
def test_vanished_buyer_keeps_purchase(ctx):
    """Client mua 5 vé rồi RST: vé đã bán vẫn tính (kho là 45), không được hoàn lại"""
    a = conn(ctx, "A")
    ask(a, "BUY 5", "OK 45")
    a.reset()
    time.sleep(0.3)
    b = conn(ctx, "B")
    ask(b, "LEFT", "LEFT 45")


# ---------------- concurrency ----------------

def burst(ctx, S, clients, k):
    cs = [conn(ctx, f"c{i}") for i in range(clients)]
    cmds = [[f"BUY {k}"] for _ in cs]
    replies = blast(cs, cmds)
    final = left_of(conn(ctx, "kiem-tra"))
    n_ok = check_stock_history(S, cmds, replies, final)
    return n_ok, final


@group("concurrency")
@args("{port}", "20")
@timeout(15)
def test_burst_50_buy_20_tickets(ctx):
    """50 client cùng BUY 1 khi kho 20 vé: đúng 20 OK, 30 SOLDOUT, các số còn lại 19..0 mỗi số một lần"""
    n_ok, final = burst(ctx, 20, 50, 1)
    if n_ok != 20 or final != 0:
        raise Fail(WA, f"kho 20 vé, 50 người mua 1 vé: có {n_ok} lệnh OK và còn {final} vé; "
                       f"mong đợi đúng 20 OK và còn 0 (kiểm tra và trừ có nằm trong cùng một lần khóa không?)")


@group("concurrency")
@args("{port}", "1")
@timeout(15)
def test_burst_50_buy_last_ticket(ctx):
    """50 client cùng tranh vé cuối cùng: đúng một người OK 0"""
    n_ok, final = burst(ctx, 1, 50, 1)
    if n_ok != 1 or final != 0:
        raise Fail(WA, f"chỉ còn 1 vé nhưng có {n_ok} lệnh OK (còn {final}): bán lố")


@group("concurrency")
@args("{port}", "50")
@timeout(15)
def test_burst_50_buy_exactly_enough(ctx):
    """50 client BUY 1 khi kho đúng 50: tất cả OK, kho về 0"""
    n_ok, final = burst(ctx, 50, 50, 1)
    if n_ok != 50 or final != 0:
        raise Fail(WA, f"kho 50 vé, 50 người mua 1 vé: có {n_ok} OK, còn {final}; mong đợi 50 OK và còn 0")


@group("concurrency")
@args("{port}", "10")
@timeout(15)
def test_burst_buy_three_each(ctx):
    """Kho 10 vé, 50 client BUY 3: đúng 3 người mua được, còn 1 vé"""
    n_ok, final = burst(ctx, 10, 50, 3)
    if n_ok != 3 or final != 1:
        raise Fail(WA, f"kho 10 vé, mỗi người mua 3: có {n_ok} OK và còn {final}; mong đợi 3 OK và còn 1")


@group("concurrency")
@args("{port}", "1000")
@timeout(20)
def test_pipelined_750_buys(ctx):
    """30 client, mỗi client dồn 25 lệnh BUY 1 (kho 1000): đủ 750 OK, số còn lại khác nhau từng đôi, kho cuối 250"""
    cs = [conn(ctx, f"c{i}") for i in range(30)]
    cmds = [["BUY 1"] * 25 for _ in cs]
    replies = blast(cs, cmds)
    final = left_of(conn(ctx, "kiem-tra"))
    n_ok = check_stock_history(1000, cmds, replies, final)
    if n_ok != 750 or final != 250:
        raise Fail(WA, f"750 lệnh BUY 1 trên kho 1000: có {n_ok} OK, còn {final}; mong đợi 750 và 250")


@group("concurrency")
@args("{port}", "400")
@timeout(25)
def test_random_quantities_conserve_stock(ctx):
    """40 client mua số lượng ngẫu nhiên 1–9 (kho 400): tổng đã bán + LEFT = 400 và MINE của từng client đúng"""
    rng = ctx.rng
    cs = [conn(ctx, f"c{i}") for i in range(40)]
    cmds = [[f"BUY {rng.randint(1, 9)}" for _ in range(rng.randint(8, 16))] for _ in cs]
    replies = blast(cs, cmds)
    final = left_of(conn(ctx, "kiem-tra"))
    check_stock_history(400, cmds, replies, final)
    for c, cm, rp in zip(cs, cmds, replies):
        want = sum(int(x.split()[1]) for x, r in zip(cm, rp) if r != "SOLDOUT")
        ask(c, "MINE", f"MINE {want}")


@group("concurrency")
@args("{port}", "100")
@timeout(20)
def test_mine_is_not_shared_between_threads(ctx):
    """20 client mua số lượng khác nhau cùng lúc: MINE của mỗi client là tổng của riêng nó"""
    cs = [conn(ctx, f"c{i}") for i in range(20)]
    cmds = [[f"BUY {i + 1}"] for i in range(20)]
    replies = blast(cs, cmds)
    final = left_of(conn(ctx, "kiem-tra"))
    check_stock_history(100, cmds, replies, final)
    for i, (c, rp) in enumerate(zip(cs, replies)):
        want = 0 if rp[0] == "SOLDOUT" else i + 1
        ask(c, "MINE", f"MINE {want}")


@group("concurrency")
def test_idle_client_does_not_block_others(ctx):
    """Client kết nối rồi im lặng không được giữ khóa hay chặn client khác"""
    idle = conn(ctx, "im-lang")
    ask(conn(ctx, "ban-dau"), "LEFT", "LEFT 100")
    with ctx.verdict(BLOCKED):
        b = conn(ctx, "B")
        b.send_line("BUY 1")
        b.expect_line("OK 99", timeout=0.8)
    idle.send_line("LEFT")
    idle.expect_line("LEFT 99")


@group("concurrency")
def test_partial_line_client_does_not_block_others(ctx):
    """Client gửi dở 'BUY ' (chưa xong lệnh) không chặn client khác"""
    a = conn(ctx, "A")
    a.send("BUY ")
    with ctx.verdict(BLOCKED):
        b = conn(ctx, "B")
        b.send_line("BUY 2")
        b.expect_line("OK 98", timeout=0.8)
    a.send("5\n")
    a.expect_line("OK 93")


@group("concurrency")
@timeout(25)
def test_client_that_never_reads_does_not_block_others(ctx):
    """Một client dồn rất nhiều LEFT mà không đọc phản hồi (send bị chặn): client khác vẫn mua được ngay.
    Đừng gọi send() khi đang giữ khóa."""
    lazy = ctx.connect(name="luoi", rcvbuf=4096)
    data = b"LEFT\n" * 1_000_000

    def pump():
        try:
            lazy.sock.sendall(data)
        except OSError:
            pass

    threading.Thread(target=pump, daemon=True).start()
    time.sleep(1.0)
    with ctx.verdict(BLOCKED):
        b = conn(ctx, "B")
        for i in range(1, 4):
            b.send_line("BUY 1")
            b.expect_line(f"OK {100 - i}", timeout=1.5)
    ctx.expect_alive("khi một client không đọc phản hồi")


# ---------------- stress ----------------

@group("stress")
@args("{port}", "100000")
@timeout(20)
def test_random_commands_vs_model(ctx):
    """1500 lệnh ngẫu nhiên (hợp lệ và không) của một client, so với mô hình"""
    rng = ctx.rng
    c = conn(ctx)
    m = Model(100000)
    pool = ["BUY 1", "BUY 2", "BUY 99", "BUY 0001", "BUY 9999", "BUY 10000", "BUY 0", "BUY -1", "BUY x", "LEFT", "MINE",
            "buy 1", "LEFT ", "", "QUIT2", "BUY  3"]
    for start in range(0, 1500, 50):
        lines = [rng.choice(pool) for _ in range(50)]
        c.send("".join(x + "\n" for x in lines))
        for x in lines:
            c.expect_line(m.feed(x), timeout=3.0)


@group("stress")
@args("{port}", "1500")
@timeout(30)
def test_four_clients_2000_buys_each(ctx):
    """4 client, mỗi client 2000 lệnh BUY 1 dồn lại, kho 1500: đúng 1500 OK, 6500 SOLDOUT, không bán lố"""
    cs = [conn(ctx, f"c{i}") for i in range(4)]
    cmds = [["BUY 1"] * 2000 for _ in cs]
    replies = blast(cs, cmds, timeout=20.0)
    final = left_of(conn(ctx, "kiem-tra"))
    n_ok = check_stock_history(1500, cmds, replies, final)
    if n_ok != 1500 or final != 0:
        raise Fail(WA, f"có {n_ok} lệnh OK và còn {final} vé; mong đợi 1500 và 0")


@group("stress")
@args("{port}", "100000")
@timeout(40)
def test_300_sessions_fd_leak(ctx):
    """300 phiên (6 đợt x 50 client): hết 256 fd nếu quên close(fd). Tổng 300 vé đã bán, kho còn 99700"""
    for r in range(6):
        cs = [conn(ctx, f"d{r}c{i}") for i in range(50)]
        cmds = [["BUY 1"] for _ in cs]
        replies = blast(cs, cmds, timeout=5.0)
        for rp in replies:
            if parse_ok(rp[0]) is None:
                raise Fail(WA, "kho còn rất nhiều vé nhưng nhận SOLDOUT")
        for i, c in enumerate(cs):
            if i % 3 == 0:
                c.send_line("QUIT")
                c.expect_line("BYE")
                c.expect_closed()
            elif i % 3 == 1:
                ctx.close_quietly(c)
            else:
                c.reset()
                ctx.close_quietly(c)
        time.sleep(0.05)
    last = conn(ctx, "cuoi")
    ask(last, "LEFT", "LEFT 99700")


@group("stress")
@args("{port}", "2000")
@timeout(40)
def test_waves_of_clients_conserve_stock(ctx):
    """5 đợt, mỗi đợt 50 client mua ngẫu nhiên 1–5 vé x 6 lần (kho 2000): tổng bán + kho còn lại luôn bằng 2000"""
    rng = ctx.rng
    sold = 0
    for w in range(5):
        cs = [conn(ctx, f"w{w}c{i}") for i in range(50)]
        cmds = [[f"BUY {rng.randint(1, 5)}" for _ in range(6)] for _ in cs]
        replies = blast(cs, cmds, timeout=8.0)
        for cm, rp in zip(cmds, replies):
            sold += sum(int(x.split()[1]) for x, r in zip(cm, rp) if r != "SOLDOUT")
        probe = conn(ctx, f"p{w}")
        left = left_of(probe)
        if sold + left != 2000:
            raise Fail(WA, f"sau đợt {w + 1}: đã bán {sold}, còn {left}; tổng phải là 2000")
        for c in cs:
            ctx.close_quietly(c)
