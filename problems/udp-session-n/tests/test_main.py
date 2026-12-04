# Thiết kế: docs/TEST-DESIGN.md.
import time

from njlib import LIMIT, WA, Fail, args, cases, group, sample, timeout


class Model:
    """Mô hình chuẩn: phiên theo địa chỉ nguồn (ở đây là tên client), tối đa N, cấp số nhỏ nhất còn trống."""

    def __init__(self, limit):
        self.limit = limit
        self.slot = {}

    def run(self, who, cmd):
        if cmd == "HELLO":
            if who in self.slot:
                return "ERR ALREADY"
            used = set(self.slot.values())
            free = [s for s in range(1, self.limit + 1) if s not in used]
            if not free:
                return "FULL"
            self.slot[who] = free[0]
            return f"WELCOME {free[0]}"
        if cmd.startswith("SAY "):
            return f"ECHO {cmd[4:]}" if who in self.slot else "ERR NOT_REGISTERED"
        if cmd == "COUNT":
            return f"COUNT {len(self.slot)}" if who in self.slot else "ERR NOT_REGISTERED"
        if cmd == "BYE":
            if who not in self.slot:
                return "ERR NOT_REGISTERED"
            del self.slot[who]
            return "GOODBYE"
        return "ERR UNKNOWN"


def ask(u, cmd, want, timeout=1.0):
    u.send(cmd)
    u.expect(want, timeout=timeout)


def reg(ctx, want, name=None):
    u = ctx.udp(name or f"u{want}")
    with ctx.verdict(LIMIT):
        ask(u, "HELLO", f"WELCOME {want}")
    return u


@sample
@args("{port}", "2")
def test_register_and_full(ctx):
    """N=2: hai client đăng ký được WELCOME 1, 2; client thứ ba nhận FULL"""
    a, b = reg(ctx, 1), reg(ctx, 2)
    c = ctx.udp("c")
    with ctx.verdict(LIMIT):
        ask(c, "HELLO", "FULL")
    ask(a, "SAY xin chao", "ECHO xin chao")
    ask(b, "COUNT", "COUNT 2")


@sample
@args("{port}", "2")
def test_bye_frees_slot(ctx):
    """N=2: client rời đi bằng BYE thì chỗ được cấp lại cho client mới (số nhỏ nhất còn trống)"""
    a, b = reg(ctx, 1), reg(ctx, 2)
    ask(a, "BYE", "GOODBYE")
    c = reg(ctx, 1, "c")
    ask(c, "COUNT", "COUNT 2")
    ask(a, "SAY toi da roi", "ERR NOT_REGISTERED")


# ---------------- basic ----------------

@group("basic")
def test_not_registered(ctx):
    """Chưa HELLO: SAY / COUNT / BYE đều trả ERR NOT_REGISTERED; lệnh lạ trả ERR UNKNOWN"""
    u = ctx.udp("u")
    for cmd, want in [("SAY a", "ERR NOT_REGISTERED"), ("COUNT", "ERR NOT_REGISTERED"), ("BYE", "ERR NOT_REGISTERED"),
                      ("PING", "ERR UNKNOWN"), ("", "ERR UNKNOWN")]:
        ask(u, cmd, want)


@group("basic")
def test_hello_twice_is_already(ctx):
    """HELLO lần hai từ cùng một địa chỉ: ERR ALREADY, vẫn giữ chỗ cũ, không chiếm thêm chỗ"""
    a = reg(ctx, 1)
    ask(a, "HELLO", "ERR ALREADY")
    ask(a, "COUNT", "COUNT 1")
    b = reg(ctx, 2)
    ask(a, "COUNT", "COUNT 2")


@group("basic")
@cases(("SAY ", "ECHO "), ("SAY  hai dau cach", "ECHO  hai dau cach"), ("SAY a b c", "ECHO a b c"), ("SAY SAY", "ECHO SAY"),
       ("SAY HELLO", "ECHO HELLO"), ("SAY\tx", "ERR UNKNOWN"), ("SAY", "ERR UNKNOWN"), ("say x", "ERR UNKNOWN"),
       ("COUNT ", "ERR UNKNOWN"), ("count", "ERR UNKNOWN"), ("HELLOX", "ERR UNKNOWN"), ("HELLO ", "ERR UNKNOWN"),
       ("BYE now", "ERR UNKNOWN"), ("bye", "ERR UNKNOWN"), title="Đã đăng ký: {0!r} → {1!r}")
def test_registered_commands(ctx, cmd, want):
    u = reg(ctx, 1)
    ask(u, cmd, want)
    ask(u, "COUNT", "COUNT 1")


@group("basic")
@args("{port}", "4")
def test_lowest_slot_reuse(ctx):
    """N=4: sau khi hai client rời đi, client mới nhận số nhỏ nhất còn trống (không theo thứ tự rời đi)"""
    cs = [reg(ctx, i + 1) for i in range(4)]
    ask(cs[2], "BYE", "GOODBYE")
    ask(cs[0], "BYE", "GOODBYE")
    reg(ctx, 1, "n1")
    reg(ctx, 3, "n3")


@group("basic")
def test_reply_goes_to_sender(ctx):
    """Hai client gửi xen kẽ: mỗi client chỉ nhận phản hồi của chính mình"""
    a, b = reg(ctx, 1), reg(ctx, 2)
    for i in range(8):
        a.send(f"SAY a{i}")
        b.send(f"SAY b{i}")
        a.expect(f"ECHO a{i}")
        b.expect(f"ECHO b{i}")
    a.expect_nothing(0.2)
    b.expect_nothing(0.2)


# ---------------- edge ----------------

@group("edge")
@args("{port}", "1")
def test_n_equals_one(ctx):
    """N=1: một client; client thứ hai bị FULL cho tới khi người đầu BYE"""
    a = reg(ctx, 1)
    b = ctx.udp("b")
    ask(b, "HELLO", "FULL")
    ask(b, "SAY x", "ERR NOT_REGISTERED")
    ask(a, "BYE", "GOODBYE")
    ask(b, "HELLO", "WELCOME 1")
    c = ctx.udp("c")
    ask(c, "HELLO", "FULL")


@group("edge")
@args("{port}", "50")
@timeout(15)
def test_n_50(ctx):
    """N=50: 50 client WELCOME 1..50, client 51 FULL, COUNT 50"""
    cs = [reg(ctx, i + 1) for i in range(50)]
    x = ctx.udp("x")
    ask(x, "HELLO", "FULL")
    ask(cs[10], "COUNT", "COUNT 50")
    ask(cs[49], "SAY cuoi", "ECHO cuoi")


@group("edge")
@args("{port}", "2")
def test_full_does_not_register(ctx):
    """N=2: client bị FULL không được ghi vào bảng (không SAY được, không chiếm chỗ khi người khác rời)"""
    a, b = reg(ctx, 1), reg(ctx, 2)
    x = ctx.udp("x")
    for _ in range(5):
        ask(x, "HELLO", "FULL")
    ask(x, "SAY hi", "ERR NOT_REGISTERED")
    ask(a, "BYE", "GOODBYE")
    reg(ctx, 1, "y")
    z = ctx.udp("z")
    ask(z, "HELLO", "FULL")
    ask(b, "COUNT", "COUNT 2")


@group("edge")
@args("{port}", "3")
def test_same_host_different_ports_are_different_clients(ctx):
    """Ba socket cùng máy, khác cổng, là ba client khác nhau (so cả IP lẫn cổng)"""
    a, b, c = reg(ctx, 1), reg(ctx, 2), reg(ctx, 3)
    ask(b, "COUNT", "COUNT 3")


@group("edge")
@cases(1, 100, 500, 1000, 1400, title="SAY với nội dung dài {0} byte")
def test_long_say(ctx, n):
    u = reg(ctx, 1)
    text = "".join(ctx.rng.choice("abcxyz 0123") for _ in range(n)).strip() or "a"
    ask(u, "SAY " + text, "ECHO " + text)


@group("edge")
def test_trailing_newline_and_crlf(ctx):
    """Datagram kết thúc bằng '\\n' hoặc '\\r\\n': bỏ ký tự xuống dòng cuối rồi xử lý"""
    u = ctx.udp("u")
    ask(u, "HELLO\n", "WELCOME 1")
    ask(u, "SAY abc\r\n", "ECHO abc")
    ask(u, "COUNT\n", "COUNT 1")


@group("edge")
def test_empty_datagram(ctx):
    """Datagram rỗng (0 byte): ERR UNKNOWN, server vẫn sống"""
    u = ctx.udp("u")
    ask(u, "", "ERR UNKNOWN")
    ctx.expect_alive("sau datagram rỗng")
    ask(u, "HELLO", "WELCOME 1")


# ---------------- robust / stress ----------------

@group("robust")
def test_every_datagram_one_reply(ctx):
    """Mỗi datagram được trả lời đúng một datagram, kể cả khi gửi dồn 30 datagram liền nhau"""
    u = reg(ctx, 1)
    for i in range(30):
        u.send(f"SAY m{i}")
    for i in range(30):
        u.expect(f"ECHO m{i}", timeout=2.0)
    u.expect_nothing(0.2)


@group("robust")
@args("{port}", "3")
def test_client_vanishes_without_bye(ctx):
    """Client biến mất không BYE vẫn giữ chỗ (UDP không có đóng kết nối): client khác vẫn đăng ký được tới N, server không chết"""
    a = reg(ctx, 1)
    a.close()
    b = reg(ctx, 2)
    c = reg(ctx, 3)
    x = ctx.udp("x")
    ask(x, "HELLO", "FULL")
    ctx.expect_alive("sau khi client biến mất")


@group("stress")
@args("{port}", "5")
@timeout(25)
def test_random_vs_model(ctx):
    """N=5: 8 client, 500 lệnh ngẫu nhiên (HELLO / SAY / COUNT / BYE / rác), chờ từng phản hồi, so với mô hình"""
    rng = ctx.rng
    names = [f"C{i}" for i in range(8)]
    udp = {n: ctx.udp(n) for n in names}
    m = Model(5)
    for _ in range(500):
        n = rng.choice(names)
        cmd = rng.choice(["HELLO", "HELLO", "SAY " + rng.choice(["a", "xin chao", "", " x"]), "COUNT", "BYE", "BYE", "PING", "say a", ""])
        want = m.run(n, cmd)
        ask(udp[n], cmd, want, timeout=1.5)


@group("stress")
@args("{port}", "50")
@timeout(25)
def test_many_clients_churn(ctx):
    """N=50: 300 lượt đăng ký - BYE xen kẽ trên 60 socket, so với mô hình"""
    rng = ctx.rng
    names = [f"C{i}" for i in range(60)]
    udp = {n: ctx.udp(n) for n in names}
    m = Model(50)
    for _ in range(300):
        n = rng.choice(names)
        cmd = rng.choice(["HELLO", "HELLO", "HELLO", "BYE", "COUNT", "SAY z"])
        ask(udp[n], cmd, m.run(n, cmd), timeout=1.5)
