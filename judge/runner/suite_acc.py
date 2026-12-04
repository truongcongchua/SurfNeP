"""Bộ test dùng chung cho 3 bài "một giao thức, ba kiến trúc": acc-select / acc-fork / acc-thread.

Giao thức "máy cộng dồn": mỗi client có một tổng riêng (sum) và một bộ đếm riêng (cnt).
    kết nối  -> READY
    ADD <n>  -> OK <sum mới>      (n = '-'? + 1..10 chữ số, |n| <= 10^9; sai -> ERR, trạng thái giữ nguyên)
    SUM      -> SUM <sum>
    COUNT    -> COUNT <cnt>       (số lần ADD thành công)
    RESET    -> OK 0
    QUIT     -> BYE rồi đóng
    khác     -> ERR               (kể cả dòng rỗng, chữ thường, thiếu/thừa tham số)

Dùng trong tests/test_main.py:
    from suite_acc import acc_suite
    globals().update(acc_suite("select" | "fork" | "thread"))
"""
import re
import time

from njlib import BLOCKED, WA, Fail, cases, group, sample, timeout

_NUM = re.compile(r"-?[0-9]{1,10}")
LIMIT_ABS = 10 ** 9


class Acc:
    def __init__(self):
        self.s = 0
        self.k = 0

    def run(self, line):
        """Trả về (dòng phản hồi, có đóng kết nối không)."""
        if line.endswith("\r"):
            line = line[:-1]
        if line == "SUM":
            return f"SUM {self.s}", False
        if line == "COUNT":
            return f"COUNT {self.k}", False
        if line == "RESET":
            self.s = self.k = 0
            return "OK 0", False
        if line == "QUIT":
            return "BYE", True
        if line.startswith("ADD "):
            tok = line[4:]
            if _NUM.fullmatch(tok) and abs(int(tok)) <= LIMIT_ABS:
                self.s += int(tok)
                self.k += 1
                return f"OK {self.s}", False
        return "ERR", False


def random_line(rng, junk=True):
    r = rng.random()
    if r < 0.45:
        return f"ADD {rng.choice([rng.randint(-1000, 1000), rng.randint(-LIMIT_ABS, LIMIT_ABS), 0, LIMIT_ABS, -LIMIT_ABS])}"
    if r < 0.58:
        return "SUM"
    if r < 0.68:
        return "COUNT"
    if r < 0.72:
        return "RESET"
    if not junk:
        return "SUM"
    return rng.choice(["ADD", "ADD ", "ADD x", "ADD 1x", "ADD 1000000001", "ADD -1000000001", "ADD 12345678901", "ADD +5",
                       "ADD 1.5", "add 5", "Sum", "SUM ", "SUM 1", "COUNT 1", "RESET now", "HELLO", "", " ", "ADD -",
                       "ADD --5", "ADD 0x10", "ADD 5 5", "QUIT now", "ADD 00000000007", "ADD 0000000007", "ADD -0", "ADD 007"])


def hello(ctx, name=None):
    c = ctx.connect(name=name)
    c.expect_line("READY", timeout=1.5)
    return c


def ask(c, cmd, want, timeout=1.5):
    c.send_line(cmd)
    got = c.recv_line(timeout=timeout)
    if got != want:
        raise Fail(WA, f"{c.name}: gửi {cmd!r}, mong đợi {want!r}, nhận được {got!r}")


def run_model(c, m, cmds, pipelined=False, rng=None, chunks=None):
    """Gửi cmds, so từng phản hồi với mô hình m. pipelined: dồn vào một lần gửi; chunks=(lo,hi): cắt vụn."""
    plan = []
    for x in cmds:
        want, quit_ = m.run(x)
        plan.append((x, want, quit_))
        if quit_:
            break
    if chunks:
        c.send_chunks("".join(x + "\n" for x, _, _ in plan), rng, chunks[0], chunks[1], delay=0)
    elif pipelined:
        c.send("".join(x + "\n" for x, _, _ in plan))
    for x, want, quit_ in plan:
        if not (pipelined or chunks):
            c.send_line(x)
        got = c.recv_line(timeout=2.0)
        if got != want:
            raise Fail(WA, f"{c.name}: lệnh {x!r}: mong đợi {want!r}, nhận được {got!r}")
        if quit_:
            c.expect_closed(timeout=1.5)


def acc_suite(arch):
    T = {}

    def add(fn):
        T[fn.__name__] = fn
        return fn

    # ---------------- sample ----------------
    @add
    @sample
    def test_basic_session(ctx):
        """READY, ADD, SUM, COUNT, RESET, QUIT"""
        c = hello(ctx)
        for cmd, want in [("ADD 5", "OK 5"), ("ADD -2", "OK 3"), ("SUM", "SUM 3"), ("COUNT", "COUNT 2"),
                          ("RESET", "OK 0"), ("SUM", "SUM 0"), ("COUNT", "COUNT 0")]:
            ask(c, cmd, want)
        ask(c, "QUIT", "BYE")
        c.expect_closed()

    @add
    @sample
    def test_two_clients_have_own_sum(ctx):
        """Hai client cộng xen kẽ: mỗi client chỉ thấy tổng của chính mình"""
        a, b = hello(ctx, "A"), hello(ctx, "B")
        ask(a, "ADD 10", "OK 10")
        ask(b, "ADD 1", "OK 1")
        ask(a, "ADD 10", "OK 20")
        ask(b, "SUM", "SUM 1")
        ask(a, "SUM", "SUM 20")

    # ---------------- basic ----------------
    @add
    @group("basic")
    def test_greeting_exact(ctx):
        """Lời chào đúng một dòng READY, không gửi gì thêm nếu client im lặng"""
        c = ctx.connect()
        c.expect_line("READY", timeout=1.5)
        c.expect_silence(0.3)

    @add
    @group("basic")
    @cases(("ADD 0", "OK 0"), ("ADD 7", "OK 7"), ("ADD -7", "OK -7"), ("ADD -0", "OK 0"), ("ADD 007", "OK 7"),
           ("ADD 1000000000", "OK 1000000000"), ("ADD -1000000000", "OK -1000000000"),
           ("ADD 0000000007", "OK 7"), ("ADD 0000000000", "OK 0"), title="ADD hợp lệ: {0!r} → {1!r}")
    def test_add_valid(ctx, cmd, want):
        c = hello(ctx)
        ask(c, cmd, want)
        ask(c, "COUNT", "COUNT 1")

    @add
    @group("basic")
    @cases("ADD", "ADD ", "ADD x", "ADD 1x", "ADD x1", "ADD +5", "ADD 1.5", "ADD --5", "ADD -", "ADD 0x10", "ADD 5 5",
           "ADD 1e3", "ADD ١", "ADD 1000000001", "ADD -1000000001", "ADD 12345678901", "ADD 00000000007",
           "ADD 9999999999", "ADD -9999999999", title="ADD sai: {0!r} → ERR, trạng thái không đổi")
    def test_add_invalid(ctx, cmd):
        c = hello(ctx)
        ask(c, "ADD 4", "OK 4")
        ask(c, cmd, "ERR")
        ask(c, "SUM", "SUM 4")
        ask(c, "COUNT", "COUNT 1")

    @add
    @group("basic")
    @cases("add 5", "Add 5", "sum", "Sum", "count", "reset", "quit", "Quit", "SUM ", " SUM", "COUNT 1", "RESET 0",
           "SUMM", "HELLO", "?", "ADDD 5", "ADD5", title="Không phải lệnh: {0!r} → ERR")
    def test_not_a_command(ctx, line):
        c = hello(ctx)
        ask(c, line, "ERR")
        ask(c, "SUM", "SUM 0")

    @add
    @group("basic")
    def test_quit_variants_are_errors(ctx):
        """'QUIT now', 'QUIT ' không phải QUIT: ERR và kết nối vẫn mở"""
        c = hello(ctx)
        for x in ["QUIT now", "QUIT ", " QUIT", "QUITT"]:
            ask(c, x, "ERR")
        ask(c, "QUIT", "BYE")
        c.expect_closed()

    @add
    @group("basic")
    def test_reset_clears_both(ctx):
        """RESET xóa cả tổng lẫn bộ đếm, rồi cộng tiếp từ 0"""
        c = hello(ctx)
        for v in (3, 4, 5):
            c.send_line(f"ADD {v}")
            c.recv_line()
        ask(c, "RESET", "OK 0")
        ask(c, "COUNT", "COUNT 0")
        ask(c, "ADD 2", "OK 2")
        ask(c, "COUNT", "COUNT 1")

    @add
    @group("basic")
    def test_count_counts_only_valid_adds(ctx):
        """COUNT chỉ đếm ADD thành công (ADD sai và các lệnh khác không tính)"""
        c = hello(ctx)
        run_model(c, Acc(), ["ADD 1", "ADD x", "ADD 2", "SUM", "ADD 99999999999", "COUNT", "RESET", "ADD 5", "COUNT"])

    # ---------------- edge ----------------
    @add
    @group("edge")
    def test_sum_exceeds_int(ctx):
        """Tổng vượt int: 5 lần ADD 1000000000 → 5000000000 (dùng long long)"""
        c = hello(ctx)
        for k in range(1, 6):
            ask(c, "ADD 1000000000", f"OK {k * 10 ** 9}")

    @add
    @group("edge")
    def test_negative_big_sum(ctx):
        """Tổng âm lớn: -5 * 10^9, rồi cộng lại về 0"""
        c = hello(ctx)
        for k in range(1, 6):
            ask(c, "ADD -1000000000", f"OK {-k * 10 ** 9}")
        for k in range(4, -1, -1):
            ask(c, "ADD 1000000000", f"OK {-k * 10 ** 9}")
        ask(c, "SUM", "SUM 0")

    @add
    @group("edge")
    def test_many_adds_big_total(ctx):
        """3000 lần ADD 1000000000: tổng 3 * 10^12"""
        c = hello(ctx)
        m = Acc()
        run_model(c, m, ["ADD 1000000000"] * 3000, pipelined=True)
        ask(c, "SUM", "SUM 3000000000000")
        ask(c, "COUNT", "COUNT 3000")

    @add
    @group("edge")
    def test_empty_and_blank_lines(ctx):
        """Dòng rỗng và dòng chỉ có dấu cách → ERR (mỗi dòng một phản hồi)"""
        c = hello(ctx)
        c.send("\n \n\r\n  \nSUM\n")
        c.expect_lines(["ERR", "ERR", "ERR", "ERR", "SUM 0"])

    @add
    @group("edge")
    def test_crlf(ctx):
        """Dòng kết thúc bằng \\r\\n: bỏ \\r"""
        c = hello(ctx)
        c.send("ADD 3\r\nSUM\r\nCOUNT\r\nQUIT\r\n")
        c.expect_lines(["OK 3", "SUM 3", "COUNT 1", "BYE"])
        c.expect_closed()

    @add
    @group("edge")
    @cases(10, 50, 100, 150, 199, title="Dòng rác dài {0} byte → ERR")
    def test_long_garbage_line(ctx, n):
        c = hello(ctx)
        c.send_line("x" * n)
        c.expect_line("ERR")
        ask(c, "ADD 1", "OK 1")

    @add
    @group("edge")
    @cases(63, 126, 189, 190, 196, title="Dòng {0} chữ x + 'SUM' (dòng dài ≤ 200 byte) vẫn là MỘT dòng ERR")
    def test_long_line_ending_with_command(ctx, n):
        c = hello(ctx)
        c.send_line("x" * n + "SUM")
        c.expect_line("ERR")
        ask(c, "SUM", "SUM 0")

    @add
    @group("edge")
    def test_greeting_per_connection(ctx):
        """Mỗi kết nối mới được READY và bắt đầu từ tổng 0, dù client trước đó đã cộng nhiều"""
        for k in range(5):
            c = hello(ctx, f"lan{k}")
            ask(c, "SUM", "SUM 0")
            ask(c, "ADD 100", "OK 100")
            c.close()
            time.sleep(0.05)

    # ---------------- stream ----------------
    @add
    @group("stream")
    def test_byte_by_byte(ctx):
        """Gửi từng byte một (cách nhau 5 ms)"""
        c = hello(ctx)
        c.send_slowly("ADD 12\nSUM\r\n", chunk=1, delay=0.005)
        c.expect_lines(["OK 12", "SUM 12"])

    @add
    @group("stream")
    def test_pipelined_commands(ctx):
        """100 lệnh dính nhau trong một lần gửi"""
        rng = ctx.rng
        c = hello(ctx)
        run_model(c, Acc(), [random_line(rng) for _ in range(100)], pipelined=True)

    @add
    @group("stream")
    def test_random_fragments(ctx):
        """300 lệnh ngẫu nhiên cắt thành mảnh 1–9 byte"""
        rng = ctx.rng
        c = hello(ctx)
        run_model(c, Acc(), [random_line(rng) for _ in range(300)], rng=rng, chunks=(1, 9))

    @add
    @group("stream")
    def test_split_inside_command_word(ctx):
        """Lệnh bị cắt đôi giữa chừng, chờ một chút rồi gửi nốt"""
        c = hello(ctx)
        for head, tail, want in [("AD", "D 5\n", "OK 5"), ("SU", "M\n", "SUM 5"), ("ADD", " 1\n", "OK 6"), ("COUNT", "\n", "COUNT 2")]:
            c.send(head)
            time.sleep(0.08)
            c.send(tail)
            c.expect_line(want)

    @add
    @group("stream")
    def test_cr_and_lf_split(ctx):
        """'\\r' và '\\n' đến ở hai lần gửi khác nhau"""
        c = hello(ctx)
        c.send("ADD 8\r")
        time.sleep(0.08)
        c.send("\nSUM\r")
        c.expect_line("OK 8")
        time.sleep(0.08)
        c.send("\n")
        c.expect_line("SUM 8")

    @add
    @group("stream")
    def test_quit_mid_batch(ctx):
        """QUIT giữa một khối lệnh dính nhau: trả lời các lệnh trước, BYE, đóng; bỏ các lệnh sau"""
        c = hello(ctx)
        c.send("ADD 1\nADD 2\nQUIT\nADD 3\nSUM\n")
        c.expect_lines(["OK 1", "OK 3", "BYE"])
        c.expect_closed()

    # ---------------- robust ----------------
    @add
    @group("robust")
    def test_half_close_still_answered(ctx):
        """Client gửi lệnh rồi shutdown chiều gửi: vẫn nhận đủ phản hồi rồi mới bị đóng"""
        c = hello(ctx)
        c.send("ADD 5\nSUM\n")
        c.shutdown_write()
        c.expect_lines(["OK 5", "SUM 5"])
        c.expect_closed(timeout=1.5)

    @add
    @group("robust")
    def test_close_mid_line_server_survives(ctx):
        """Client đóng khi đang gửi dở dòng (kể cả RST): server sống, client khác vẫn đúng"""
        for how in ("close", "reset"):
            a = hello(ctx, "A" + how)
            a.send("ADD 9")
            (a.close if how == "close" else a.reset)()
        time.sleep(0.2)
        ctx.expect_alive("sau khi client đóng giữa dòng")
        b = hello(ctx, "B")
        ask(b, "SUM", "SUM 0")

    @add
    @group("robust")
    def test_connect_and_leave_silently(ctx):
        """20 client kết nối rồi đóng ngay, không gửi gì"""
        for k in range(20):
            hello(ctx, f"im{k}").close()
        ctx.expect_alive("sau 20 client im lặng")
        b = hello(ctx, "ben")
        ask(b, "ADD 1", "OK 1")

    @add
    @group("robust")
    def test_non_ascii_garbage_line(ctx):
        """Dòng chứa byte cao (không phải ASCII) → ERR; server tiếp tục hoạt động"""
        c = hello(ctx)
        c.send(b"AD\xffD 5\n\xff\xfe\x01\nSUM\n")
        c.expect_lines(["ERR", "ERR", "SUM 0"])

    @add
    @group("robust")
    def test_client_never_reads(ctx):
        """Client gửi 200 lệnh rồi không đọc phản hồi; client khác vẫn được phục vụ ngay"""
        lazy = hello(ctx, "luoi")
        lazy.send("SUM\n" * 200)
        with ctx.verdict(BLOCKED):
            b = hello(ctx, "B")
            ask(b, "ADD 2", "OK 2", timeout=0.6)

    # ---------------- concurrency ----------------
    @add
    @group("concurrency")
    @timeout(15)
    def test_burst_connect_then_use(ctx):
        """3 đợt, mỗi đợt 40 client kết nối dồn dập (chưa ai gửi gì), rồi mỗi client dùng riêng tổng của mình"""
        for wave in range(3):
            cs = [ctx.connect(name=f"W{wave}C{i}") for i in range(40)]
            for i, c in enumerate(cs):
                c.expect_line("READY", timeout=2.0)
            for i, c in enumerate(cs):
                ask(c, f"ADD {i + 1}", f"OK {i + 1}")
            for i, c in enumerate(cs):
                ask(c, "SUM", f"SUM {i + 1}")
            for c in cs:
                ctx.close_quietly(c)
            time.sleep(0.1)

    @add
    @group("concurrency")
    def test_idle_client_does_not_block(ctx):
        """Client im lặng / gửi dở dòng không làm treo client khác; phần dở ghép đúng khi gửi nốt"""
        idle = hello(ctx, "idle")
        idle.send("ADD 4")
        with ctx.verdict(BLOCKED):
            b = hello(ctx, "B")
            ask(b, "ADD 1", "OK 1", timeout=0.6)
        idle.send("2\n")
        idle.expect_line("OK 42")

    @add
    @group("concurrency")
    def test_state_not_shared_ten_clients(ctx):
        """10 client, mỗi client cộng một giá trị riêng, rồi cùng hỏi SUM: không lẫn tổng của nhau"""
        cs = [hello(ctx, f"C{i}") for i in range(10)]
        for i, c in enumerate(cs):
            ask(c, f"ADD {(i + 1) * 100}", f"OK {(i + 1) * 100}")
        for i, c in enumerate(cs):
            ask(c, "SUM", f"SUM {(i + 1) * 100}")
            ask(c, "COUNT", "COUNT 1")

    @add
    @group("concurrency")
    def test_state_not_inherited_by_new_client(ctx):
        """Client mới vào sau khi người khác đã cộng: tổng bắt đầu từ 0 (không dùng chung biến)"""
        a = hello(ctx, "A")
        ask(a, "ADD 77", "OK 77")
        b = hello(ctx, "B")
        ask(b, "SUM", "SUM 0")
        ask(b, "ADD 1", "OK 1")
        ask(a, "SUM", "SUM 77")

    @add
    @group("concurrency")
    def test_slot_reuse_keeps_no_old_state(ctx):
        """Client cũ rời đi, client mới (có thể trùng fd/ô) không thừa hưởng tổng cũ"""
        for k in range(12):
            a = hello(ctx, f"A{k}")
            ask(a, "ADD 5", "OK 5")
            ask(a, "ADD 5", "OK 10")
            if k % 2:
                ask(a, "QUIT", "BYE")
            else:
                a.close()
            time.sleep(0.04)
            b = hello(ctx, f"B{k}")
            ask(b, "SUM", "SUM 0")
            ask(b, "COUNT", "COUNT 0")
            b.close()
            time.sleep(0.04)

    @add
    @group("concurrency")
    def test_interleaved_two_clients(ctx):
        """Hai client gửi xen kẽ từng lệnh, mỗi bên đúng với mô hình riêng"""
        rng = ctx.rng
        a, b = hello(ctx, "A"), hello(ctx, "B")
        ma, mb = Acc(), Acc()
        for _ in range(150):
            c, m = (a, ma) if rng.random() < 0.5 else (b, mb)
            x = random_line(rng)
            if x == "QUIT":
                continue
            want, _ = m.run(x)
            ask(c, x, want)

    @add
    @group("concurrency")
    def test_burst_from_many_clients(ctx):
        """20 client cùng gửi dồn 30 lệnh một lúc, rồi đọc: đúng thứ tự, đúng của mình"""
        rng = ctx.rng
        cs = [(hello(ctx, f"C{i}"), Acc(), [random_line(rng) for _ in range(30)]) for i in range(20)]
        plans = []
        for c, m, cmds in cs:
            cmds = [x for x in cmds if x != "QUIT"]
            c.send("".join(x + "\n" for x in cmds))
            plans.append((c, [m.run(x)[0] for x in cmds], cmds))
        with ctx.verdict(BLOCKED):
            for c, wants, cmds in plans:
                for x, w in zip(cmds, wants):
                    got = c.recv_line(timeout=2.0)
                    if got != w:
                        raise Fail(WA, f"{c.name}: lệnh {x!r}: mong đợi {w!r}, nhận được {got!r}")

    if arch == "fork":
        @add
        @group("stress")
        @timeout(15)
        def test_no_zombies(ctx):
            """20 client rời đi (QUIT / đóng / RST): tiến trình cha phải thu dọn hết tiến trình con"""
            for i in range(20):
                c = hello(ctx, f"Z{i}")
                ask(c, "ADD 1", "OK 1")
                if i % 3 == 0:
                    ask(c, "QUIT", "BYE")
                (c.close if i % 3 == 1 else c.reset)()
            time.sleep(1.0)
            z = ctx.zombies()
            if z:
                raise Fail(WA, f"còn {z} tiến trình zombie — cần waitpid() trong handler SIGCHLD")
            ask(hello(ctx, "sau"), "SUM", "SUM 0")

        @add
        @group("stress")
        @timeout(15)
        def test_simultaneous_exit_no_zombies(ctx):
            """30 client rời đi gần như cùng lúc (SIGCHLD bị gộp): handler phải waitpid trong vòng while"""
            cs = [hello(ctx, f"C{i}") for i in range(30)]
            for c in cs:
                c.reset()
            time.sleep(1.0)
            z = ctx.zombies()
            if z:
                raise Fail(WA, f"còn {z} zombie sau khi 30 client rời đi cùng lúc — waitpid(-1, ..., WNOHANG) phải nằm trong vòng while")
            ask(hello(ctx, "sau"), "SUM", "SUM 0")

    @add
    @group("stress")
    @timeout(20)
    def test_300_sessions_fd_leak(ctx):
        """300 phiên liên tiếp (QUIT / đóng / RST xen kẽ): quên close() là hết 256 fd"""
        for k in range(300):
            c = hello(ctx, f"S{k}")
            ask(c, "ADD 1", "OK 1")
            if k % 3 == 0:
                ask(c, "QUIT", "BYE")
            elif k % 3 == 1:
                c.close()
            else:
                c.reset()
            ctx.close_quietly(c)
            if k % 3:
                time.sleep(0.005)
        time.sleep(0.2)
        ask(hello(ctx, "cuoi"), "SUM", "SUM 0")

    @add
    @group("stress")
    @timeout(25)
    def test_random_many_vs_model(ctx):
        """15 client, 1500 lệnh ngẫu nhiên xen kẽ (có vào/ra), chờ từng phản hồi, so với mô hình"""
        rng = ctx.rng
        live = {}
        nxt = 0
        for step in range(1500):
            if (not live or rng.random() < 0.03) and len(live) < 15:
                nxt += 1
                live[nxt] = (hello(ctx, f"C{nxt}"), Acc())
            elif live and rng.random() < 0.02:
                k = rng.choice(list(live))
                c, m = live.pop(k)
                (c.close if rng.random() < 0.5 else c.reset)()
                time.sleep(0.03)
            else:
                k = rng.choice(list(live))
                c, m = live[k]
                x = random_line(rng)
                if x == "QUIT":
                    continue
                want, _ = m.run(x)
                ask(c, x, want, timeout=2.0)

    @add
    @group("stress")
    @timeout(20)
    def test_60_clients_together(ctx):
        """60 client mở cùng lúc, mỗi client 12 lệnh ngẫu nhiên gửi dồn, đọc lại và so với mô hình riêng"""
        rng = ctx.rng
        cs = [(hello(ctx, f"C{i}"), Acc()) for i in range(60)]
        plans = []
        for c, m in cs:
            cmds = [x for x in (random_line(rng) for _ in range(12)) if x != "QUIT"]
            c.send("".join(x + "\n" for x in cmds))
            plans.append((c, cmds, [m.run(x)[0] for x in cmds]))
        for c, cmds, wants in plans:
            for x, w in zip(cmds, wants):
                got = c.recv_line(timeout=2.0)
                if got != w:
                    raise Fail(WA, f"{c.name}: lệnh {x!r}: mong đợi {w!r}, nhận được {got!r}")

    return T
