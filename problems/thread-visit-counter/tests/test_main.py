import os
import time

from njlib import BLOCKED, WA, Fail, cases, group, sample, timeout


def visit_number(c, timeout=2.0):
    """Đọc 'VISIT <n>' rồi chờ server đóng kết nối. Trả về n."""
    line = c.recv_line(timeout=timeout)
    if not line.startswith("VISIT ") or not line[6:].isdigit() or str(int(line[6:])) != line[6:]:
        raise Fail(WA, f"{c.name}: mong đợi 'VISIT <số>', nhận được {line!r}")
    c.expect_closed(timeout=1.5)
    return int(line[6:])


def file_value(ctx, wait=0.3):
    time.sleep(wait)
    try:
        s = ctx.read_file("counter.txt")
    except FileNotFoundError:
        raise Fail(WA, "chưa có tệp counter.txt")
    if not s.strip().isdigit():
        raise Fail(WA, f"counter.txt chứa {s[:60]!r}, mong đợi một số nguyên")
    return int(s.strip())


def put_counter(ctx, text):
    path = os.path.join(ctx.workdir, "counter.txt")
    with open(path, "w", newline="") as fh:
        fh.write(text)
    os.chmod(path, 0o666)


@sample
def test_first_visit(ctx):
    """Kết nối đầu tiên (chưa có counter.txt): VISIT 1, rồi server đóng; counter.txt chứa 1"""
    c = ctx.connect()
    if visit_number(c) != 1:
        raise Fail(WA, "lượt đầu tiên phải là VISIT 1")
    if file_value(ctx) != 1:
        raise Fail(WA, "counter.txt phải chứa 1")


@sample
def test_five_in_a_row(ctx):
    """Năm client lần lượt: VISIT 1 … VISIT 5, counter.txt chứa 5"""
    for k in range(1, 6):
        got = visit_number(ctx.connect(name=f"c{k}"))
        if got != k:
            raise Fail(WA, f"client {k}: nhận VISIT {got}")
    if file_value(ctx) != 5:
        raise Fail(WA, "counter.txt phải chứa 5")


@group("basic")
def test_greeting_exact_format(ctx):
    """Phản hồi đúng 'VISIT 1\\n' (8 byte), không thừa byte, rồi đóng"""
    c = ctx.connect()
    data = c.recv_all_until_close(timeout=2.0)
    if data != b"VISIT 1\n":
        raise Fail(WA, f"nhận {data!r}, mong đợi b'VISIT 1\\n'")


@group("basic")
def test_client_sends_nothing_server_still_answers(ctx):
    """Client không gửi gì: server tự gửi VISIT và đóng (không chờ dữ liệu từ client)"""
    c = ctx.connect()
    c.expect_line("VISIT 1")
    c.expect_closed()


@group("basic")
def test_leaving_client_still_counts(ctx):
    """Client đóng ngay sau khi kết nối vẫn được tính một lượt"""
    ctx.connect(name="roi-som").close()
    time.sleep(0.4)
    ctx.expect_alive("sau client đóng sớm")
    if visit_number(ctx.connect(name="sau")) != 2:
        raise Fail(WA, "kết nối thứ hai phải là VISIT 2 (kết nối đóng sớm vẫn được tính)")


@group("edge")
@cases(("100\n", 101), ("100", 101), ("0\n", 1), ("  7 \n", 8), ("41\n\n", 42), ("999999999\n", 1000000000),
       ("2147483647\n", 2147483648), title="counter.txt có sẵn {0!r} → VISIT {1}")
def test_existing_file(ctx, text, want):
    put_counter(ctx, text)
    got = visit_number(ctx.connect())
    if got != want:
        raise Fail(WA, f"counter.txt = {text!r}: mong đợi VISIT {want}, nhận VISIT {got}")
    if file_value(ctx) != want:
        raise Fail(WA, f"sau lượt này counter.txt phải chứa {want}")


@group("edge")
@cases("", "\n", "abc", "xyz\n123", "-", title="counter.txt hỏng ({0!r}) coi như 0 → VISIT 1")
def test_garbage_file(ctx, text):
    put_counter(ctx, text)
    got = visit_number(ctx.connect())
    if got != 1:
        raise Fail(WA, f"counter.txt = {text!r}: mong đợi VISIT 1, nhận VISIT {got}")
    if file_value(ctx) != 1:
        raise Fail(WA, "sau lượt này counter.txt phải chứa 1")


@group("edge")
def test_file_value_matches_last_answer(ctx):
    """Sau mỗi lượt, counter.txt khớp đúng số vừa trả cho client"""
    for k in range(1, 8):
        got = visit_number(ctx.connect(name=f"c{k}"))
        if got != k or file_value(ctx, wait=0.05) != k:
            raise Fail(WA, f"lượt {k}: client nhận {got}, tệp chứa {file_value(ctx, 0)}")


@group("edge")
def test_old_file_is_overwritten_not_appended(ctx):
    """Ghi đè tệp (không nối thêm): sau 3 lượt counter.txt vẫn chỉ là MỘT số"""
    for k in range(3):
        visit_number(ctx.connect(name=f"c{k}"))
    time.sleep(0.2)
    s = ctx.read_file("counter.txt")
    if s.split() != ["3"]:
        raise Fail(WA, f"counter.txt chứa {s!r}, mong đợi đúng một số 3")


@group("concurrency")
@timeout(15)
def test_fifty_at_once(ctx):
    """50 client kết nối cùng lúc: các số trả về đúng là 1..50, mỗi số một lần, tệp chứa 50"""
    cs = [ctx.connect(name=f"c{i}") for i in range(50)]
    got = sorted(visit_number(c, timeout=3.0) for c in cs)
    if got != list(range(1, 51)):
        dup = sorted({x for x in got if got.count(x) > 1})
        raise Fail(WA, f"các số nhận được không phải 1..50 (trùng: {dup[:8]}) — 'đọc-cộng-ghi' có nằm trong vùng khóa mutex không?")
    if file_value(ctx) != 50:
        raise Fail(WA, "counter.txt phải chứa 50")


@group("concurrency")
@timeout(20)
def test_waves_of_forty(ctx):
    """5 đợt, mỗi đợt 40 client cùng lúc: tổng cộng 200 số khác nhau 1..200, đợt sau lớn hơn đợt trước"""
    seen = []
    for w in range(5):
        cs = [ctx.connect(name=f"w{w}c{i}") for i in range(40)]
        nums = [visit_number(c, timeout=3.0) for c in cs]
        if min(nums) <= (max(seen) if seen else 0):
            raise Fail(WA, f"đợt {w + 1}: số {min(nums)} không lớn hơn mọi số của đợt trước")
        seen += nums
    if sorted(seen) != list(range(1, 201)):
        raise Fail(WA, "200 lượt phải cho đúng các số 1..200, mỗi số một lần")
    if file_value(ctx) != 200:
        raise Fail(WA, "counter.txt phải chứa 200")


@group("concurrency")
def test_slow_client_does_not_block_others(ctx):
    """Client kết nối rồi không đọc gì không làm chậm client khác"""
    lazy = ctx.connect(name="luoi")
    with ctx.verdict(BLOCKED):
        n = visit_number(ctx.connect(name="B"), timeout=0.8)
    if n != 2:
        raise Fail(WA, f"client thứ hai phải nhận VISIT 2, nhận VISIT {n}")
    lazy.expect_line("VISIT 1")


@group("concurrency")
@timeout(15)
def test_random_arrivals(ctx):
    """80 client đến ngẫu nhiên trong 1,5 giây (có đợt trùng nhau): các số 1..80 mỗi số đúng một lần"""
    rng = ctx.rng
    times = sorted(rng.choice([rng.uniform(0, 1.5), 0.5, 0.5, 1.0]) for _ in range(80))
    start = time.monotonic()
    cs = []
    for dt in times:
        wait = start + dt - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        cs.append(ctx.connect(name=f"r{len(cs) + 1}"))
    got = sorted(visit_number(c, timeout=3.0) for c in cs)
    if got != list(range(1, 81)):
        raise Fail(WA, "80 lượt phải cho đúng các số 1..80, mỗi số một lần")


@group("robust")
def test_half_close_and_reset_clients(ctx):
    """Client shutdown chiều gửi, client RST: server vẫn sống và tiếp tục đếm đúng"""
    a = ctx.connect(name="A")
    a.shutdown_write()
    if visit_number(a) != 1:
        raise Fail(WA, "lượt 1 sai")
    b = ctx.connect(name="B")
    time.sleep(0.2)
    b.reset()
    time.sleep(0.2)
    ctx.expect_alive("sau client RST")
    got = visit_number(ctx.connect(name="C"))
    if got != 3:
        raise Fail(WA, f"client thứ ba phải nhận VISIT 3, nhận VISIT {got}")


@group("stress")
@timeout(25)
def test_300_visits_fd_leak(ctx):
    """300 lượt (6 đợt x 50): hết 256 fd nếu quên close(fd) hoặc fclose(counter.txt). Số cuối cùng phải là 300"""
    last = 0
    for r in range(6):
        cs = [ctx.connect(name=f"d{r}c{i}") for i in range(50)]
        nums = [visit_number(c, timeout=3.0) for c in cs]
        last = max(last, max(nums))
        for c in cs:
            ctx.close_quietly(c)
    if last != 300 or file_value(ctx) != 300:
        raise Fail(WA, f"sau 300 lượt, số lớn nhất là {last} và tệp chứa {file_value(ctx, 0)}, mong đợi 300")
