# Thiết kế: docs/TEST-DESIGN.md. Phần "tối đa N client" dùng chung: judge/runner/suites.py (maxn_suite).
import time

from njlib import BLOCKED, LIMIT, WA, Fail, args, cases, group, sample, timeout
from suites import maxn_suite


def hello(ctx, name=None):
    c = ctx.connect(name=name)
    c.expect_line("WELCOME")
    return c


@sample
def test_ping_echo_quit(ctx):
    """PING, ECHO và QUIT cơ bản"""
    c = hello(ctx)
    for cmd, want in [("hello", "ECHO hello"), ("", "ECHO "), ("a b  c", "ECHO a b  c"),
                      ("PING", "PONG"), ("ping", "ECHO ping")]:
        c.send_line(cmd)
        c.expect_line(want)
    c.send_line("QUIT")
    c.expect_line("BYE")
    c.expect_closed()


@sample
@args("{port}", "2")
def test_full(ctx):
    """N=2: client thứ 3 nhận FULL và bị đóng, client cũ vẫn dùng được"""
    a, b = hello(ctx, "A"), hello(ctx, "B")
    with ctx.verdict(LIMIT):
        extra = ctx.connect(name="C")
        extra.expect_line("FULL")
        extra.expect_closed()
    a.send_line("PING")
    a.expect_line("PONG")
    b.send_line("x")
    b.expect_line("ECHO x")


# ---------------- basic ----------------

@group("basic")
@cases(("PING ", "ECHO PING "), (" PING", "ECHO  PING"), ("QUIT ", "ECHO QUIT "), ("quit", "ECHO quit"),
       ("PINGX", "ECHO PINGX"), ("ECHO", "ECHO ECHO"), ("PONG", "ECHO PONG"), ("\t", "ECHO \t"),
       title="Không phải lệnh: {0!r} → {1!r}")
def test_not_a_command(ctx, line, want):
    c = hello(ctx)
    c.send_line(line)
    c.expect_line(want)
    c.send_line("PING")
    c.expect_line("PONG")


@group("basic")
def test_each_client_has_own_connection(ctx):
    """Hai client nói xen kẽ: mỗi client chỉ nhận ECHO của chính mình"""
    a, b = hello(ctx, "A"), hello(ctx, "B")
    for i in range(10):
        a.send_line(f"a{i}")
        b.send_line(f"b{i}")
        a.expect_line(f"ECHO a{i}")
        b.expect_line(f"ECHO b{i}")


@group("basic")
@args("{port}", "3")
def test_slot_freed_after_quit_and_close(ctx):
    """N=3: sau khi một client QUIT và một client đóng, hai chỗ trống được dùng lại"""
    cs = [hello(ctx, f"C{i}") for i in range(3)]
    cs[0].send_line("QUIT")
    cs[0].expect_line("BYE")
    cs[1].close()
    time.sleep(0.3)
    with ctx.verdict(LIMIT):
        a, b = hello(ctx, "A"), hello(ctx, "B")
        extra = ctx.connect(name="thua")
        extra.expect_line("FULL")
    for c in (cs[2], a, b):
        c.send_line("PING")
        c.expect_line("PONG")


# ---------------- edge ----------------

@group("edge")
@cases(1, 255, 256, 511, 512, 1000, title="Dòng dài {0} ký tự")
def test_long_line(ctx, n):
    c = hello(ctx)
    line = "".join(ctx.rng.choice("abcxyz 0123") for _ in range(n))
    c.send_line(line)
    c.expect_line("ECHO " + line)


@group("edge")
def test_crlf_and_empty(ctx):
    """'\\r\\n', dòng rỗng, dòng chỉ có '\\r'"""
    c = hello(ctx)
    c.send("PING\r\nQ\r\n\r\n\n\r\n")
    c.expect_lines(["PONG", "ECHO Q", "ECHO ", "ECHO ", "ECHO "])
    c.send("QUIT\r\n")
    c.expect_line("BYE")


# ---------------- stream ----------------

@group("stream")
def test_fragmented_and_coalesced(ctx):
    """Dòng bị cắt vụn và nhiều dòng dính nhau"""
    c = hello(ctx)
    c.send_slowly("xin chao\r\n", chunk=1, delay=0.01)
    c.expect_line("ECHO xin chao")
    c.send("a\nb\nPING\nc\n")
    c.expect_lines(["ECHO a", "ECHO b", "PONG", "ECHO c"])


@group("stream")
def test_random_fragments_300_lines(ctx):
    """300 dòng ngẫu nhiên cắt thành mảnh 1–40 byte"""
    rng = ctx.rng
    c = hello(ctx)
    lines = ["".join(rng.choice("abc DEF\t123") for _ in range(rng.randint(0, 60))) for _ in range(300)]
    lines = [l for l in lines if l.rstrip("\r") not in ("PING", "QUIT")]
    c.send_chunks("".join(l + "\n" for l in lines), rng, 1, 40, delay=0)
    for l in lines:
        c.expect_line("ECHO " + l, timeout=2)


@group("stream")
def test_burst_1000_lines(ctx):
    """1000 dòng dính nhau trong một lần gửi"""
    c = hello(ctx)
    c.send("".join(f"dong {i}\n" for i in range(1000)))
    for i in range(1000):
        c.expect_line(f"ECHO dong {i}", timeout=2)


# ---------------- concurrency ----------------

@group("concurrency")
def test_idle_client_does_not_block(ctx):
    """Một client im lặng hoặc gửi dở dòng không làm treo client khác"""
    idle = hello(ctx, "idle")
    idle.send("na")
    with ctx.verdict(BLOCKED):
        b = hello(ctx, "B")
        b.send_line("ping")
        b.expect_line("ECHO ping", timeout=0.5)
    idle.send("m\n")
    idle.expect_line("ECHO nam")


@group("concurrency")
@args("{port}", "10")
def test_interleaved_random(ctx):
    """N=10: 10 client gửi xen kẽ ngẫu nhiên, mỗi client chỉ nhận đúng dòng của mình"""
    rng = ctx.rng
    cs = [hello(ctx, f"C{i}") for i in range(10)]
    with ctx.verdict(BLOCKED):
        for r in range(8):
            order = list(range(10))
            rng.shuffle(order)
            for i in order:
                cs[i].send_chunks(f"C{i} vong {r}\n", rng, 1, 6, delay=0)
            for i in order:
                cs[i].expect_line(f"ECHO C{i} vong {r}", timeout=1.5)


@group("concurrency")
@args("{port}", "50")
@timeout(15)
def test_fifty_clients_hold(ctx):
    """N=50: 50 client cùng giữ kết nối và dùng song song (một tiến trình con mỗi client), client 51 bị FULL"""
    cs = [hello(ctx, f"C{i}") for i in range(50)]
    with ctx.verdict(LIMIT):
        x = ctx.connect(name="thua")
        x.expect_line("FULL")
        x.expect_closed()
    for i, c in enumerate(cs):
        c.send_line(f"id {i}")
    for i, c in enumerate(cs):
        c.expect_line(f"ECHO id {i}", timeout=2)


# ---------------- stress: zombie ----------------

@group("stress")
@args("{port}", "10")
@timeout(15)
def test_no_zombies(ctx):
    """N=10: 20 client rời đi (QUIT / đóng / RST) và 10 kết nối bị FULL: không được còn tiến trình zombie"""
    for i in range(20):
        c = hello(ctx, f"Z{i}")
        if i % 3 == 0:
            c.send_line("QUIT")
            c.expect_line("BYE")
        (c.close if i % 3 == 1 else c.reset)()
        time.sleep(0.03)
    cs = [hello(ctx, f"F{i}") for i in range(10)]
    for k in range(10):
        x = ctx.connect(name=f"X{k}")
        x.expect_line("FULL")
    for c in cs:
        c.close()
    time.sleep(1.0)
    z = ctx.zombies()
    if z:
        raise Fail(WA, f"còn {z} tiến trình zombie — cần waitpid() trong handler SIGCHLD")
    c = hello(ctx, "sau")
    c.send_line("PING")
    c.expect_line("PONG")


@group("stress")
@args("{port}", "30")
@timeout(15)
def test_simultaneous_exit_no_zombies(ctx):
    """N=30: 30 client rời đi gần như cùng lúc (SIGCHLD bị gộp): handler phải waitpid trong vòng while"""
    cs = [hello(ctx, f"C{i}") for i in range(30)]
    for c in cs:
        c.reset()
    time.sleep(1.0)
    z = ctx.zombies()
    if z:
        raise Fail(WA, f"còn {z} zombie sau khi 30 client rời đi cùng lúc — waitpid(-1, ..., WNOHANG) phải nằm trong vòng while")
    with ctx.verdict(LIMIT):
        cs2 = [hello(ctx, f"D{i}") for i in range(30)]
    cs2[0].send_line("PING")
    cs2[0].expect_line("PONG")


@group("stress")
@args("{port}", "10")
@timeout(15)
def test_count_model_random(ctx):
    """N=10: 120 lần vào/ra ngẫu nhiên, luôn đúng với mô hình số chỗ (chỗ chỉ trả sau khi con kết thúc)"""
    rng = ctx.rng
    live, k = [], 0
    for step in range(120):
        if (rng.random() < 0.55 and len(live) < 10) or not live:
            k += 1
            with ctx.verdict(LIMIT):
                live.append(hello(ctx, f"C{k}"))
        else:
            c = live.pop(rng.randrange(len(live)))
            if rng.random() < 0.5:
                c.send_line("QUIT")
                c.expect_line("BYE")
                c.expect_closed()
            else:
                (c.close if rng.random() < 0.5 else c.reset)()
            time.sleep(0.1)
        if len(live) == 10:
            with ctx.verdict(LIMIT):
                x = ctx.connect(name=f"thua{step}")
                x.expect_line("FULL")
                x.expect_closed()


globals().update(maxn_suite(ping=("PING", "PONG")))
