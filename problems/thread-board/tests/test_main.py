# Thiết kế: docs/TEST-DESIGN.md.
import re
import time

from njlib import BLOCKED, WA, Fail, cases, group, sample, timeout

MAX_MSG, MAX_LEN = 1000, 100


class Board:
    """Mô hình chuẩn của bảng tin dùng chung: run(dòng) -> danh sách dòng phản hồi."""

    def __init__(self):
        self.msgs = []

    def run(self, line):
        if line.startswith("POST "):
            t = line[5:]
            if not 1 <= len(t) <= MAX_LEN:
                return ["ERR BAD"]
            if len(self.msgs) >= MAX_MSG:
                return ["ERR FULL"]
            self.msgs.append(t)
            return [f"OK {len(self.msgs)}"]
        if line.startswith("GET "):
            a = line[4:]
            if not re.fullmatch(r"[0-9]{1,6}", a):
                return ["ERR BAD"]
            i = int(a)
            return [f"MSG {i} {self.msgs[i - 1]}"] if 1 <= i <= len(self.msgs) else ["ERR NOT_FOUND"]
        if line == "COUNT":
            return [f"COUNT {len(self.msgs)}"]
        if line.startswith("LAST "):
            a = line[5:]
            if not re.fullmatch(r"[0-9]{1,4}", a) or int(a) < 1:
                return ["ERR BAD"]
            m = min(int(a), len(self.msgs))
            return [f"OK {m}"] + [f"{len(self.msgs) - i} {self.msgs[len(self.msgs) - i - 1]}" for i in range(m)]
        if line == "QUIT":
            return ["BYE"]
        return ["ERR BAD"]


def talk(c, m, line, timeout=2.0):
    """Gửi một lệnh, so toàn bộ phản hồi với mô hình m."""
    want = m.run(line)
    c.send_line(line)
    for w in want:
        c.expect_line(w, timeout=timeout)


def read_block(c, timeout=3.0):
    """Đọc 'OK m' rồi m dòng; trả về danh sách (id, text)."""
    head = c.recv_line(timeout=timeout)
    mm = re.fullmatch(r"OK ([0-9]+)", head)
    if not mm:
        raise Fail(WA, f"{c.name}: mong đợi 'OK <m>', nhận {head!r}")
    out = []
    for _ in range(int(mm.group(1))):
        ln = c.recv_line(timeout=timeout)
        p = ln.split(" ", 1)
        if len(p) != 2 or not p[0].isdigit():
            raise Fail(WA, f"{c.name}: dòng {ln!r} không có dạng '<id> <text>'")
        out.append((int(p[0]), p[1]))
    return out


@sample
def test_post_get_count_last(ctx):
    """POST, GET, COUNT, LAST, QUIT cơ bản"""
    c = ctx.connect()
    m = Board()
    for line in ["COUNT", "POST xin chao", "POST hello world", "GET 1", "GET 2", "GET 3", "COUNT", "LAST 5", "LAST 1"]:
        talk(c, m, line)
    c.send_line("QUIT")
    c.expect_line("BYE")
    c.expect_closed()


@sample
def test_two_clients_share_board(ctx):
    """Hai client dùng chung một bảng tin: tin của A, B đều thấy, id liên tục"""
    a, b = ctx.connect(name="A"), ctx.connect(name="B")
    m = Board()
    talk(a, m, "POST tu A")
    talk(b, m, "POST tu B")
    talk(a, m, "GET 2")
    talk(b, m, "GET 1")
    talk(b, m, "LAST 10")
    talk(a, m, "COUNT")


# ---------------- basic ----------------

@group("basic")
@cases("POST", "POST ", "GET", "GET ", "GET x", "GET 1x", "GET -1", "GET 1.0", "GET 1 2", "GET 0000001", "LAST", "LAST x", "LAST 0",
       "LAST 00000", "LAST 10000", "LAST -1", "LAST 1 1", "post a", "Count", "COUNT ", "COUNT 1", "QUIT now", "HELLO", "", " ",
       title="Lệnh sai: {0!r} → ERR BAD")
def test_bad_commands(ctx, line):
    c = ctx.connect()
    m = Board()
    talk(c, m, "POST a")
    talk(c, m, line)
    talk(c, m, "COUNT")


@group("basic")
@cases("GET 0", "GET 2", "GET 999999", "GET 000000", "GET 002", title="Không có tin: {0!r} → ERR NOT_FOUND")
def test_not_found(ctx, line):
    c = ctx.connect()
    m = Board()
    talk(c, m, "POST a")
    talk(c, m, line)


@group("basic")
def test_ids_consecutive_across_clients(ctx):
    """Ba client POST xen kẽ: id liên tục 1, 2, 3, … theo thứ tự thực hiện"""
    cs = [ctx.connect(name=f"c{i}") for i in range(3)]
    m = Board()
    for k in range(12):
        talk(cs[k % 3], m, f"POST tin {k}")
    for k in (1, 6, 12):
        talk(cs[(k + 1) % 3], m, f"GET {k}")


@group("basic")
def test_last_order_and_clamp(ctx):
    """LAST k: mới nhất trước, tối đa k tin; k lớn hơn số tin thì trả hết; bảng rỗng trả 'OK 0'"""
    c = ctx.connect()
    m = Board()
    talk(c, m, "LAST 3")
    for i in range(5):
        talk(c, m, f"POST m{i}")
    for line in ["LAST 1", "LAST 3", "LAST 5", "LAST 6", "LAST 9999", "LAST 0001"]:
        talk(c, m, line)


@group("basic")
def test_board_survives_client_leaving(ctx):
    """Tin vẫn còn sau khi client đăng tin rời đi"""
    a = ctx.connect(name="A")
    m = Board()
    talk(a, m, "POST toi se di")
    a.close()
    time.sleep(0.2)
    b = ctx.connect(name="B")
    talk(b, m, "GET 1")
    talk(b, m, "POST con lai")
    talk(b, m, "LAST 2")


# ---------------- edge ----------------

@group("edge")
@cases(1, 2, 50, 99, 100, title="Tin dài {0} ký tự được nhận")
def test_text_lengths_ok(ctx, n):
    c = ctx.connect()
    m = Board()
    text = "".join(ctx.rng.choice("abcxyz0123") for _ in range(n))
    talk(c, m, "POST " + text)
    talk(c, m, "GET 1")


@group("edge")
@cases(101, 150, 200, title="Tin dài {0} ký tự bị ERR BAD, không ghi vào bảng")
def test_text_too_long(ctx, n):
    c = ctx.connect()
    m = Board()
    talk(c, m, "POST " + "x" * n)
    talk(c, m, "COUNT")


@group("edge")
def test_text_with_spaces_and_symbols(ctx):
    """Tin có dấu cách (cả đầu và cuối), ký tự lạ, từ khóa giả"""
    c = ctx.connect()
    m = Board()
    for t in ["a b  c", " dau cach", "cuoi cach ", "POST POST", "GET 1", "LAST 3", "|*&^%$#@!", "\ttab", "x" * 100, "a"]:
        talk(c, m, "POST " + t)
    for i in range(1, 11):
        talk(c, m, f"GET {i}")
    talk(c, m, "LAST 10")


@group("edge")
@timeout(20)
def test_board_full_1000(ctx):
    """Đủ 1000 tin: tin thứ 1001 trả ERR FULL và không làm đổi bảng; LAST 9999 trả đủ 1000 dòng"""
    c = ctx.connect()
    m = Board()
    c.send("".join(f"POST tin so {i}\n" for i in range(1000)))
    for i in range(1000):
        c.expect_line(f"OK {i + 1}", timeout=3)
        m.run(f"POST tin so {i}")
    for line in ["POST tin thua", "POST tin thua nua", "COUNT", "GET 1000", "GET 1001"]:
        talk(c, m, line)
    c.send_line("LAST 9999")
    got = read_block(c)
    if len(got) != 1000 or got[0][0] != 1000 or got[-1][0] != 1:
        raise Fail(WA, f"LAST 9999 phải trả 1000 dòng từ id 1000 xuống 1, nhận {len(got)} dòng")


@group("edge")
def test_crlf(ctx):
    """Dòng kết thúc bằng \\r\\n: bỏ \\r"""
    c = ctx.connect()
    c.send("POST abc\r\nGET 1\r\nCOUNT\r\nLAST 1\r\nQUIT\r\n")
    c.expect_lines(["OK 1", "MSG 1 abc", "COUNT 1", "OK 1", "1 abc", "BYE"])


# ---------------- stream ----------------

@group("stream")
def test_byte_by_byte(ctx):
    """Gửi từng byte một"""
    c = ctx.connect()
    c.send_slowly("POST xin chao\nGET 1\n", chunk=1, delay=0.004)
    c.expect_lines(["OK 1", "MSG 1 xin chao"])


@group("stream")
def test_pipelined_and_random_fragments(ctx):
    """400 lệnh ngẫu nhiên cắt thành mảnh 1–9 byte, so với mô hình"""
    rng = ctx.rng
    m = Board()
    c = ctx.connect()
    lines = []
    for _ in range(400):
        r = rng.random()
        if r < 0.5:
            lines.append("POST " + "".join(rng.choice("abc xyz 12") for _ in range(rng.randint(0, 110))))
        elif r < 0.7:
            lines.append(f"GET {rng.randint(0, 80)}")
        elif r < 0.8:
            lines.append("COUNT")
        elif r < 0.9:
            lines.append(f"LAST {rng.randint(0, 12)}")
        else:
            lines.append(rng.choice(["", "x", "GET", "POST", "LAST 99999"]))
    plan = [(x, m.run(x)) for x in lines]
    c.send_chunks("".join(x + "\n" for x in lines), rng, 1, 9, delay=0)
    for x, want in plan:
        for w in want:
            got = c.recv_line(timeout=3)
            if got != w:
                raise Fail(WA, f"lệnh {x!r}: mong đợi {w!r}, nhận {got!r}")


@group("stream")
def test_quit_mid_batch(ctx):
    """QUIT giữa khối lệnh dính nhau: trả lời lệnh trước, BYE, đóng; bỏ lệnh sau (POST sau QUIT không được ghi)"""
    c = ctx.connect()
    c.send("POST a\nQUIT\nPOST b\n")
    c.expect_lines(["OK 1", "BYE"])
    c.expect_closed()
    d = ctx.connect(name="d")
    d.send_line("COUNT")
    d.expect_line("COUNT 1")


# ---------------- robust ----------------

@group("robust")
def test_leave_mid_line_and_mid_post(ctx):
    """Client gửi dở 'POST abc' rồi đóng / RST: không ghi gì, server sống"""
    for how in ("close", "reset"):
        a = ctx.connect(name=how)
        a.send("POST abc")
        (a.close if how == "close" else a.reset)()
    time.sleep(0.2)
    ctx.expect_alive("sau client đóng giữa dòng")
    b = ctx.connect(name="b")
    talk(b, Board(), "COUNT")


@group("robust")
@timeout(25)
def test_client_that_never_reads_does_not_block_posts(ctx):
    """Client yêu cầu LAST 9999 nhiều lần mà không đọc (bộ đệm đầy): client khác vẫn POST/GET bình thường (không gửi khi đang giữ khóa)"""
    filler = ctx.connect(name="filler")
    filler.send("".join(f"POST {'x' * 99}{i % 10}\n" for i in range(1000)))
    for _ in range(1000):
        filler.recv_line(timeout=3)
    lazy = ctx.connect(name="luoi", rcvbuf=4096)
    lazy.send("LAST 9999\n" * 40)
    time.sleep(0.5)
    m = Board()
    for i in range(1000):
        m.msgs.append(f"{'x' * 99}{i % 10}")
    with ctx.verdict(BLOCKED):
        b = ctx.connect(name="b")
        b.send_line("COUNT")
        b.expect_line("COUNT 1000", timeout=1.0)
        b.send_line("GET 7")
        b.expect_line("MSG 7 " + m.msgs[6], timeout=1.0)


# ---------------- concurrency ----------------

@group("concurrency")
@timeout(25)
def test_thirty_posters_unique_ids(ctx):
    """30 client, mỗi client gửi dồn 25 POST: 750 id khác nhau 1..750 (không trùng, không sót); mỗi GET trả đúng tin của người đăng"""
    cs = [ctx.connect(name=f"P{i}") for i in range(30)]
    for i, c in enumerate(cs):
        c.send("".join(f"POST c{i} tin {k}\n" for k in range(25)))
    owner = {}
    for i, c in enumerate(cs):
        for k in range(25):
            line = c.recv_line(timeout=4.0)
            mm = re.fullmatch(r"OK ([0-9]+)", line)
            if not mm:
                raise Fail(WA, f"{c.name}: mong đợi 'OK <id>', nhận {line!r}")
            mid = int(mm.group(1))
            if mid in owner:
                raise Fail(WA, f"id {mid} bị cấp hai lần — thao tác tăng bộ đếm + ghi mảng có nằm trong vùng khóa mutex không?")
            owner[mid] = f"c{i} tin {k}"
    if sorted(owner) != list(range(1, 751)):
        raise Fail(WA, "750 POST phải cho đúng các id 1..750")
    r = cs[0]
    r.send_line("COUNT")
    r.expect_line("COUNT 750")
    for mid in (1, 2, 100, 375, 749, 750):
        r.send_line(f"GET {mid}")
        r.expect_line(f"MSG {mid} {owner[mid]}")


@group("concurrency")
@timeout(25)
def test_last_snapshot_is_consistent_while_posting(ctx):
    """Trong khi 10 client đăng tin dồn dập, client đọc LAST 20 liên tục: mỗi khối là các id liên tiếp giảm dần, văn bản khớp với id"""
    posters = [ctx.connect(name=f"P{i}") for i in range(10)]
    reader = ctx.connect(name="doc")
    for i, c in enumerate(posters):
        c.send("".join(f"POST c{i} tin {k}\n" for k in range(30)))
    blocks = []
    for _ in range(25):
        reader.send_line("LAST 20")
        blocks.append(read_block(reader, timeout=4.0))
    owner = {}
    for i, c in enumerate(posters):
        for k in range(30):
            mid = int(c.recv_line(timeout=4.0)[3:])
            owner[mid] = f"c{i} tin {k}"
    for blk in blocks:
        for a, b in zip(blk, blk[1:]):
            if a[0] != b[0] + 1:
                raise Fail(WA, f"khối LAST không phải các id liên tiếp giảm dần: {[x[0] for x in blk]}")
        for mid, text in blk:
            if owner.get(mid) != text:
                raise Fail(WA, f"LAST trả id {mid} với văn bản {text!r}, người đăng gửi {owner.get(mid)!r}")


@group("concurrency")
@timeout(15)
def test_count_never_decreases_and_matches(ctx):
    """COUNT đọc xen kẽ với 8 client đăng tin: không bao giờ giảm; cuối cùng bằng tổng số POST"""
    posters = [ctx.connect(name=f"P{i}") for i in range(8)]
    reader = ctx.connect(name="doc")
    for i, c in enumerate(posters):
        c.send("".join(f"POST c{i} tin {k}\n" for k in range(40)))
    last = 0
    for _ in range(40):
        reader.send_line("COUNT")
        v = int(reader.recv_line(timeout=3.0).split()[1])
        if v < last:
            raise Fail(WA, f"COUNT giảm từ {last} xuống {v}")
        last = v
    for c in posters:
        for _ in range(40):
            c.recv_line(timeout=4.0)
    reader.send_line("COUNT")
    reader.expect_line("COUNT 320")


@group("stress")
@timeout(30)
def test_random_six_clients_vs_model(ctx):
    """6 client, 700 lệnh ngẫu nhiên xen kẽ (mỗi lệnh chờ phản hồi), so với mô hình bảng tin"""
    rng = ctx.rng
    cs = [ctx.connect(name=f"C{i}") for i in range(6)]
    m = Board()
    for _ in range(700):
        c = rng.choice(cs)
        r = rng.random()
        if r < 0.5:
            line = "POST " + "".join(rng.choice("abc xyz 12") for _ in range(rng.randint(0, 105)))
        elif r < 0.7:
            line = f"GET {rng.randint(0, 40)}"
        elif r < 0.8:
            line = "COUNT"
        elif r < 0.95:
            line = f"LAST {rng.randint(0, 8)}"
        else:
            line = rng.choice(["x", "GET", "LAST 99999", ""])
        talk(c, m, line)


@group("stress")
@timeout(40)
def test_300_sessions_fd_leak(ctx):
    """300 phiên liên tiếp (POST rồi QUIT / đóng / RST): quên close(fd) là hết 256 fd; bảng tin vẫn đủ 300 tin"""
    for k in range(300):
        c = ctx.connect(name=f"S{k}")
        c.send_line(f"POST phien {k}")
        c.expect_line(f"OK {k + 1}", timeout=2.0)
        if k % 3 == 0:
            c.send_line("QUIT")
            c.expect_line("BYE")
        elif k % 3 == 1:
            c.close()
        else:
            c.reset()
        ctx.close_quietly(c)
        time.sleep(0.004)
    d = ctx.connect(name="cuoi")
    d.send_line("COUNT")
    d.expect_line("COUNT 300")
    d.send_line("GET 300")
    d.expect_line("MSG 300 phien 299")
