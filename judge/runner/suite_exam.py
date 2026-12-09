"""Test dùng chung cho các đề thi thử "đúng format" (server TCP tối đa 32 client, lời chào 200 OK, quá tải 503,
mã trạng thái 4xx, phản hồi nhiều dòng). Mỗi đề cung cấp một mô hình Python có phương thức
run(conn: dict, line: str) -> (danh sách dòng phản hồi, có đóng kết nối không).

Dùng trong tests/test_main.py:
    from suite_exam import exam_server_suite, hello, ask, busy, check_script
    globals().update(exam_server_suite(Model, random_line, ping=("BALANCE", "401 NOT_LOGGED_IN"),
                                       login="LOGIN 1001 1111", script=[...]))
"""
import time

from njlib import BLOCKED, LIMIT, WA, Fail, group, timeout

MAX_CLIENTS = 32


def ask(c, cmd, want, timeout=1.5):
    """Gửi một lệnh, mong đợi một dòng (str) hoặc nhiều dòng (list)."""
    c.send_line(cmd)
    for w in [want] if isinstance(want, str) else want:
        c.expect_line(w, timeout)


def expect_reply(c, x, want, timeout=2.0):
    for w in want:
        try:
            c.expect_line(w, timeout)
        except Fail as f:
            raise Fail(f.verdict, f"{c.name}: lệnh {x!r}: {f.message}")


def check_script(ctx, Model, cmds, c=None, m=None, conn=None, pipelined=False, hello=None):
    """Chạy các lệnh trên một kết nối, so từng phản hồi với mô hình. pipelined: gửi dồn trong một lần."""
    c = c or (hello or DEFAULT.hello)(ctx)
    m = m or Model()
    conn = conn if conn is not None else {}
    plan = []
    for x in cmds:
        want, quit_ = m.run(conn, x)
        plan.append((x, want, quit_))
        if quit_:
            break
    if pipelined:
        c.send("".join(x + "\n" for x, _, _ in plan))
    for x, want, quit_ in plan:
        if not pipelined:
            c.send_line(x)
        expect_reply(c, x, want)
        if quit_:
            c.expect_closed(timeout=1.5)
    return c, m




class Io:
    """Cách bắt đầu một kết nối. Mặc định (Thi thử 4–7): server chào '200 OK', quá tải trả '503 SERVER_BUSY' rồi đóng.
    greet=None: server KHÔNG chào (client nói trước); để biết kết nối đã được server nhận, hello() gửi một lệnh
    ping=(lệnh, phản hồi) không đổi trạng thái rồi chờ phản hồi."""

    def __init__(self, greet="200 OK", busy_reply="503 SERVER_BUSY", ping=None):
        self.greet, self.busy_reply, self.ping = greet, busy_reply, ping

    def hello(self, ctx, name=None):
        c = ctx.connect(name=name)
        if self.greet is not None:
            c.expect_line(self.greet, timeout=1.5)
        else:
            c.send_line(self.ping[0])
            c.expect_line(self.ping[1], timeout=1.5)
        return c

    def busy(self, ctx, name="busy"):
        c = ctx.connect(name=name)
        c.expect_line(self.busy_reply, timeout=1.5)
        c.expect_closed(timeout=1.5)

    def check_script(self, ctx, Model, cmds, **kw):
        return check_script(ctx, Model, cmds, hello=self.hello, **kw)


DEFAULT = Io()
hello, busy = DEFAULT.hello, DEFAULT.busy


def exam_server_suite(Model, random_line, ping, login, script, garbage=(), io=DEFAULT, login2=None):
    """ping = (lệnh, phản hồi khi CHƯA đăng nhập); login = một lệnh LOGIN hợp lệ;
    script = chuỗi lệnh tiêu biểu (đã gồm LOGIN, mọi lệnh, kết thúc bằng QUIT);
    io = cách bắt đầu kết nối (Io); login2 = LOGIN hợp lệ của một tài khoản KHÁC (nếu mỗi tài khoản chỉ đăng nhập một nơi)."""
    T = {}

    def add(fn):
        T[fn.__name__] = fn
        return fn

    pcmd, pwant = ping
    login2 = login2 or login
    hello, busy = io.hello, io.busy
    no_quit = [x for x in script if x != "QUIT"]

    @add
    @group("concurrency")
    @timeout(15)
    def test_limit_32(ctx):
        """Đủ 32 kết nối: kết nối thứ 33 nhận phản hồi báo bận (503 SERVER_BUSY) rồi bị đóng; client cũ không bị ảnh hưởng"""
        cs = [hello(ctx, f"C{i}") for i in range(MAX_CLIENTS)]
        with ctx.verdict(LIMIT):
            for k in range(3):
                busy(ctx, f"X{k}")
        for i in (0, 15, 31):
            ask(cs[i], pcmd, pwant)

    @add
    @group("concurrency")
    @timeout(15)
    def test_slot_released(ctx):
        """Chỗ được trả lại khi client QUIT, đóng, hoặc bị reset; kết nối bị 503 không chiếm chỗ"""
        cs = [hello(ctx, f"C{i}") for i in range(MAX_CLIENTS)]
        with ctx.verdict(LIMIT):
            busy(ctx)
        ask(cs[0], "QUIT", "200 OK")
        cs[0].expect_closed()
        time.sleep(0.15)
        with ctx.verdict(LIMIT):
            n1 = hello(ctx, "N1")
            busy(ctx)
            busy(ctx)
        cs[1].close()
        time.sleep(0.15)
        with ctx.verdict(LIMIT):
            n2 = hello(ctx, "N2")
            busy(ctx)
        cs[2].reset()
        time.sleep(0.15)
        with ctx.verdict(LIMIT):
            n3 = hello(ctx, "N3")
            busy(ctx)
        for c in (n1, n2, n3, cs[31]):
            ask(c, pcmd, pwant)

    @add
    @group("concurrency")
    def test_idle_does_not_block(ctx):
        """Client im lặng / gửi dở lệnh không làm treo người khác"""
        idle = hello(ctx, "idle")
        idle.send(login[:-1])
        with ctx.verdict(BLOCKED):
            b = hello(ctx, "B")
            ask(b, login2, "200 OK", timeout=0.5)
            b.send_line(pcmd)
            b.recv_line(0.5)
        idle.send(login[-1] + "\n")
        idle.expect_line("200 OK")

    @add
    @group("concurrency")
    @timeout(15)
    def test_multi_client_random_vs_model(ctx):
        """10 client (có người dùng chung tài khoản) gửi 800 lệnh xen kẽ, chờ từng phản hồi, so với mô hình"""
        rng = ctx.rng
        m = Model()
        cs = [(hello(ctx, f"C{i}"), {}) for i in range(10)]
        for _ in range(800):
            i = rng.randrange(10)
            c, conn = cs[i]
            x = random_line(rng)
            c.send_line(x)
            want, quit_ = m.run(conn, x)
            expect_reply(c, x, want, 1.5)
            if quit_:
                c.expect_closed()
                cs[i] = (hello(ctx, f"C{i}'"), {})

    @add
    @group("robust")
    @timeout(20)
    def test_no_fd_leak(ctx):
        """300 lượt kết nối rồi ngắt liên tiếp (bằng QUIT, close, RST); bài nộp chỉ có 256 file descriptor"""
        for i in range(300):
            c = hello(ctx, f"c{i}")
            if i % 3 == 0:
                c.send_line("QUIT")
                c.expect_line("200 OK")
                c.expect_closed()
            elif i % 3 == 1:
                c.close()
            else:
                c.reset()
            if i % 50 == 49:
                time.sleep(0.1)
        io.check_script(ctx, Model, no_quit)

    @add
    @group("robust")
    def test_connect_and_leave_silently(ctx):
        """Kết nối rồi đóng ngay không gửi gì; gửi dở một lệnh rồi đóng; server vẫn phục vụ tiếp"""
        for i in range(5):
            c = hello(ctx, f"s{i}")
            if i % 2:
                c.send(login[:-2])
            c.close()
        time.sleep(0.15)
        io.check_script(ctx, Model, no_quit)

    @add
    @group("robust")
    def test_half_close_still_answered(ctx):
        """Client gửi các lệnh rồi đóng chiều gửi (FIN): mọi lệnh đã gửi vẫn được trả lời, rồi server đóng"""
        c = hello(ctx)
        m, conn = Model(), {}
        c.send("".join(x + "\n" for x in no_quit))
        c.shutdown_write()
        for x in no_quit:
            expect_reply(c, x, m.run(conn, x)[0])
        c.expect_closed()

    @add
    @group("robust")
    def test_garbage_bytes(ctx):
        """Byte lạ, dòng trống, lệnh sai: trả 400 theo luật, server vẫn sống"""
        io.check_script(ctx, Model, ["", "\x01\x02\x03", "\x1b[31m" + pcmd, pcmd + "\x7f", "hello", pcmd.lower(), login + " x",
                                  login, ""] + list(garbage) + [pcmd + " x", pcmd], pipelined=True)
        ctx.expect_alive()

    @add
    @group("stream")
    def test_framing_byte_by_byte(ctx):
        """Mọi lệnh bị cắt vụn từng byte"""
        c = hello(ctx)
        m, conn = Model(), {}
        for x in script:
            c.send_slowly(x + "\n", chunk=1, delay=0.004)
            want, quit_ = m.run(conn, x)
            expect_reply(c, x, want)
            if quit_:
                c.expect_closed()
                break

    @add
    @group("stream")
    def test_pipelined_in_one_send(ctx):
        """Toàn bộ kịch bản (kể cả QUIT) dính nhau trong một lần gửi"""
        io.check_script(ctx, Model, no_quit * 3 + ["QUIT"], pipelined=True)

    @add
    @group("stream")
    def test_crlf_everywhere(ctx):
        """Mọi lệnh kết thúc bằng CRLF"""
        io.check_script(ctx, Model, [x + "\r" for x in script], pipelined=True)

    @add
    @group("stream")
    def test_half_line_then_rest(ctx):
        """Nửa lệnh, nghỉ, rồi nửa còn lại; lệnh chưa có \\n thì chưa được trả lời"""
        c = hello(ctx)
        half = len(login) // 2
        c.send(login[:half])
        time.sleep(0.15)
        c.send(login[half:])
        c.expect_silence(0.2)
        c.send("\n")
        c.expect_line("200 OK")

    @add
    @group("stream")
    @timeout(12)
    def test_random_fragments_vs_model(ctx):
        """400 lệnh ngẫu nhiên cắt thành mảnh 1–20 byte, so với mô hình"""
        rng = ctx.rng
        m, conn = Model(), {}
        c = hello(ctx)
        cmds = [x for x in (random_line(rng) for _ in range(400)) if x != "QUIT"] + ["QUIT"]
        plan = [(x, m.run(conn, x)[0]) for x in cmds]
        c.send_chunks("".join(x + "\n" for x in cmds), rng, 1, 20, delay=0)
        for x, want in plan:
            expect_reply(c, x, want)
        c.expect_closed()

    @add
    @group("regression")
    def test_new_connection_not_logged_in(ctx):
        """Kết nối mới (dùng lại chỗ của client cũ đã đăng nhập) phải chưa đăng nhập"""
        for k in range(3):
            a = hello(ctx, f"cu{k}")
            ask(a, login, "200 OK")
            ask(a, "QUIT", "200 OK")
            a.expect_closed()
            time.sleep(0.05)
            b = hello(ctx, f"moi{k}")
            ask(b, pcmd, pwant)
            b.close()
            time.sleep(0.1)

    @add
    @group("stress")
    @timeout(30)
    def test_long_session_vs_model(ctx):
        """3000 lệnh ngẫu nhiên gửi dồn trên một kết nối, so với mô hình"""
        rng = ctx.rng
        cmds = [x for x in (random_line(rng) for _ in range(3000)) if x != "QUIT"]
        io.check_script(ctx, Model, cmds, pipelined=True)

    @add
    @group("stress")
    @timeout(30)
    def test_many_clients_lockstep_vs_model(ctx):
        """32 client xen kẽ 2000 lệnh (từng lệnh một, chờ phản hồi), so với mô hình"""
        rng = ctx.rng
        m = Model()
        cs = [(hello(ctx, f"C{i}"), {}) for i in range(MAX_CLIENTS)]
        for _ in range(2000):
            c, conn = rng.choice(cs)
            x = random_line(rng)
            if x == "QUIT":
                continue
            c.send_line(x)
            expect_reply(c, x, m.run(conn, x)[0], 1.5)

    return T
