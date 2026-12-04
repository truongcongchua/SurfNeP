# Thiết kế: docs/TEST-DESIGN.md.
import time

from njlib import BLOCKED, LIMIT, WA, Fail, args, cases, group, sample, timeout


def join(ctx, want, name=None):
    """Kết nối mới phải được cấp đúng chỗ số `want`."""
    c = ctx.connect(name=name or f"c{want}")
    with ctx.verdict(LIMIT):
        c.expect_line(f"SLOT {want}", timeout=1.5)
    return c


def full(ctx, name="thua"):
    c = ctx.connect(name=name)
    with ctx.verdict(LIMIT):
        c.expect_line("FULL", timeout=1.5)
        c.expect_closed(timeout=1.5)


def leave(c, how):
    if how == "quit":
        c.send_line("QUIT")
        c.expect_line("BYE")
        c.expect_closed()
    elif how == "close":
        c.close()
    else:
        c.reset()
    time.sleep(0.12)


def ask(c, cmd, want):
    c.send_line(cmd)
    c.expect_line(want, timeout=1.5)


def used(slots):
    return "USED" + "".join(f" {s}" for s in sorted(slots))


@sample
@args("{port}", "3")
def test_sequential_slots_and_full(ctx):
    """N=3: ba client được SLOT 1, 2, 3; client thứ tư nhận FULL và bị đóng"""
    a, b, c = join(ctx, 1), join(ctx, 2), join(ctx, 3)
    full(ctx)
    ask(a, "WHO", "YOU 1")
    ask(c, "WHO", "YOU 3")


@sample
@args("{port}", "3")
def test_lowest_free_slot_reused(ctx):
    """N=3: client giữ chỗ 2 rời đi thì client mới được chỗ 2 (số nhỏ nhất còn trống)"""
    a, b, c = join(ctx, 1), join(ctx, 2), join(ctx, 3)
    leave(b, "quit")
    d = join(ctx, 2, "moi")
    ask(d, "WHO", "YOU 2")
    ask(d, "LIST", "USED 1 2 3")


# ---------------- basic ----------------

@group("basic")
def test_who_and_list(ctx):
    """WHO trả đúng chỗ của mình; LIST liệt kê các chỗ đang có người, tăng dần"""
    cs = [join(ctx, i + 1) for i in range(4)]
    for i, c in enumerate(cs):
        ask(c, "WHO", f"YOU {i + 1}")
    ask(cs[2], "LIST", "USED 1 2 3 4")


@group("basic")
@cases(("who", "ERR"), ("List", "ERR"), ("WHO ", "ERR"), (" LIST", "ERR"), ("", "ERR"), ("QUIT now", "ERR"),
       ("SLOT 1", "ERR"), ("WHOAMI", "ERR"), title="Không phải lệnh: {0!r} → {1!r}")
def test_not_a_command(ctx, line, want):
    c = join(ctx, 1)
    ask(c, line, want)
    ask(c, "WHO", "YOU 1")


@group("basic")
@args("{port}", "4")
def test_gap_filled_in_order(ctx):
    """N=4: hai chỗ 1 và 3 trống: hai client kế tiếp nhận 1 rồi 3 (không phải 3 rồi 1)"""
    cs = [join(ctx, i + 1) for i in range(4)]
    leave(cs[2], "close")
    leave(cs[0], "quit")
    a = join(ctx, 1, "A")
    b = join(ctx, 3, "B")
    full(ctx)
    ask(b, "LIST", "USED 1 2 3 4")


@group("basic")
@args("{port}", "5")
def test_list_after_leaves(ctx):
    """N=5: LIST bỏ các chỗ đã trả"""
    cs = [join(ctx, i + 1) for i in range(5)]
    leave(cs[1], "quit")
    leave(cs[3], "close")
    ask(cs[0], "LIST", "USED 1 3 5")
    ask(cs[4], "WHO", "YOU 5")


@group("basic")
@args("{port}", "1")
def test_n_equals_one(ctx):
    """N=1: chỉ có chỗ 1; trả chỗ thì client sau lại nhận chỗ 1"""
    a = join(ctx, 1)
    full(ctx)
    leave(a, "quit")
    b = join(ctx, 1)
    full(ctx)
    leave(b, "rst")
    c = join(ctx, 1)
    ask(c, "LIST", "USED 1")


@group("basic")
@args("{port}", "3")
def test_leave_ways_all_free_the_slot(ctx):
    """N=3: QUIT, đóng thường và RST đều trả chỗ"""
    for how in ("quit", "close", "rst"):
        cs = [join(ctx, i + 1, f"{how}{i}") for i in range(3)]
        full(ctx, f"thua-{how}")
        leave(cs[1], how)
        n = join(ctx, 2, f"moi-{how}")
        for c in (cs[0], cs[2], n):
            ctx.close_quietly(c)
        time.sleep(0.15)


# ---------------- edge ----------------

@group("edge")
@args("{port}", "50")
@timeout(15)
def test_n_50_all_slots(ctx):
    """N=50: 50 client nhận SLOT 1..50 đúng thứ tự; client 51 bị FULL; LIST đủ 50 số"""
    cs = [join(ctx, i + 1) for i in range(50)]
    full(ctx)
    ask(cs[10], "LIST", used(range(1, 51)))
    ask(cs[49], "WHO", "YOU 50")


@group("edge")
@args("{port}", "2")
def test_full_connections_do_not_take_slots(ctx):
    """N=2: 10 kết nối bị FULL liên tiếp không chiếm chỗ; một client rời đi thì có đúng một chỗ"""
    a, b = join(ctx, 1), join(ctx, 2)
    for k in range(10):
        full(ctx, f"X{k}")
    leave(a, "quit")
    n = join(ctx, 1, "moi")
    full(ctx, "lai-thua")
    ask(n, "LIST", "USED 1 2")


@group("edge")
@args("{port}", "6")
def test_slot_number_is_lowest_not_oldest_free(ctx):
    """N=6: chỗ trống không phải chỗ vừa được trả gần nhất mà là chỗ NHỎ NHẤT"""
    cs = [join(ctx, i + 1) for i in range(6)]
    leave(cs[0], "close")  # trả 1 trước
    leave(cs[4], "close")  # rồi trả 5
    leave(cs[2], "close")  # rồi trả 3
    got = [join(ctx, s, f"n{s}") for s in (1, 3, 5)]
    full(ctx)


@group("edge")
def test_crlf_and_empty(ctx):
    """'\\r\\n': WHO\\r\\n, LIST\\r\\n; dòng rỗng và dòng chỉ có '\\r' là ERR"""
    c = join(ctx, 1)
    c.send("WHO\r\nLIST\r\n\r\n\n\r\n")
    c.expect_lines(["YOU 1", "USED 1", "ERR", "ERR", "ERR"])


# ---------------- stream ----------------

@group("stream")
def test_fragmented_and_coalesced(ctx):
    """Lệnh bị cắt vụn từng byte và nhiều lệnh dính nhau"""
    c = join(ctx, 1)
    c.send_slowly("WHO\r\n", chunk=1, delay=0.01)
    c.expect_line("YOU 1")
    c.send("LIST\nWHO\nx\nLIST\n")
    c.expect_lines(["USED 1", "YOU 1", "ERR", "USED 1"])


@group("stream")
def test_quit_mid_batch(ctx):
    """QUIT giữa khối lệnh dính nhau: trả lời các lệnh trước, BYE, đóng, bỏ phần sau; chỗ được trả lại"""
    c = join(ctx, 1)
    c.send("WHO\nQUIT\nWHO\nLIST\n")
    c.expect_lines(["YOU 1", "BYE"])
    c.expect_closed(timeout=1.5)
    time.sleep(0.15)
    join(ctx, 1, "sau")


@group("stream")
def test_random_fragments(ctx):
    """200 lệnh WHO/LIST/rác ngẫu nhiên cắt thành mảnh 1–9 byte"""
    rng = ctx.rng
    c = join(ctx, 1)
    lines = [rng.choice(["WHO", "LIST", "who", "x y", "", "LIST x"]) for _ in range(200)]
    want = [{"WHO": "YOU 1", "LIST": "USED 1"}.get(l, "ERR") for l in lines]
    c.send_chunks("".join(l + "\n" for l in lines), rng, 1, 9, delay=0)
    for w in want:
        c.expect_line(w, timeout=2)


# ---------------- robust / concurrency ----------------

@group("robust")
@args("{port}", "3")
def test_partial_line_does_not_block(ctx):
    """Client gửi dở lệnh rồi im lặng: client khác vẫn vào và được phục vụ"""
    a = join(ctx, 1)
    a.send("WH")
    with ctx.verdict(BLOCKED):
        b = join(ctx, 2)
        ask(b, "WHO", "YOU 2")
    a.send("O\n")
    a.expect_line("YOU 1")


@group("robust")
@args("{port}", "3")
def test_half_line_of_leaver_not_inherited(ctx):
    """Client gửi dở 'WH' rồi đóng; client mới nhận đúng chỗ đó gửi 'O' → ERR (không được ghép thành WHO)"""
    a = join(ctx, 1)
    a.send("WH")
    time.sleep(0.1)
    a.close()
    time.sleep(0.15)
    b = join(ctx, 1, "moi")
    ask(b, "O", "ERR")
    ask(b, "WHO", "YOU 1")


@group("robust")
@args("{port}", "3")
def test_connect_and_leave_silently(ctx):
    """Kết nối rồi đóng ngay (không đọc SLOT, không gửi gì): chỗ vẫn được trả"""
    for k in range(10):
        c = ctx.connect(name=f"z{k}")
        c.close()
        time.sleep(0.08)
    a = join(ctx, 1)
    b = join(ctx, 2)
    c = join(ctx, 3)
    full(ctx)


@group("concurrency")
@args("{port}", "20")
@timeout(15)
def test_burst_gets_distinct_slots(ctx):
    """N=20: 20 client kết nối dồn dập: mỗi chỗ 1..20 được cấp đúng một lần; client 21 bị FULL"""
    cs = [ctx.connect(name=f"b{i}") for i in range(20)]
    got = []
    for c in cs:
        line = c.recv_line(timeout=2.0)
        if not line.startswith("SLOT "):
            raise Fail(LIMIT, f"{c.name}: mong đợi SLOT, nhận {line!r}")
        got.append(int(line[5:]))
    if sorted(got) != list(range(1, 21)):
        raise Fail(WA, f"các chỗ được cấp là {sorted(got)}, mong đợi 1..20 mỗi số một lần")
    for c, s in zip(cs, got):
        ask(c, "WHO", f"YOU {s}")
    full(ctx)


@group("stress")
@args("{port}", "5")
@timeout(30)
def test_random_model(ctx):
    """N=5: 250 thao tác ngẫu nhiên (vào / QUIT / đóng / RST / WHO / LIST), so với mô hình bảng chỗ"""
    rng = ctx.rng
    live = {}  # slot -> conn
    k = 0
    for step in range(250):
        r = rng.random()
        if r < 0.35:
            k += 1
            free = [s for s in range(1, 6) if s not in live]
            if free:
                live[free[0]] = join(ctx, free[0], f"C{k}")
            else:
                full(ctx, f"C{k}")
        elif r < 0.62 and live:
            s = rng.choice(sorted(live))
            leave(live.pop(s), rng.choice(["quit", "close", "rst"]))
        elif live:
            s = rng.choice(sorted(live))
            if rng.random() < 0.5:
                ask(live[s], "WHO", f"YOU {s}")
            else:
                ask(live[s], "LIST", used(live))


@group("stress")
@args("{port}", "2")
@timeout(40)
def test_300_sessions_fd_leak(ctx):
    """N=2: 300 phiên liên tiếp (QUIT / đóng / RST xen kẽ) rồi 200 kết nối bị FULL: quên close() là hết 256 fd"""
    keep = join(ctx, 1, "giu-cho")
    for k in range(300):
        c = join(ctx, 2, f"S{k}")
        how = ["quit", "close", "rst"][k % 3]
        if how == "quit":
            c.send_line("QUIT")
            c.expect_line("BYE")
        elif how == "close":
            c.close()
        else:
            c.reset()
        ctx.close_quietly(c)
        time.sleep(0.03)
    keep2 = join(ctx, 2, "giu-cho-2")
    for k in range(200):
        x = ctx.connect(name=f"F{k}")
        with ctx.verdict(LIMIT):
            x.expect_line("FULL", timeout=2.0)
        x.close()
        ctx.close_quietly(x)
    ask(keep, "LIST", "USED 1 2")
    ask(keep2, "WHO", "YOU 2")
