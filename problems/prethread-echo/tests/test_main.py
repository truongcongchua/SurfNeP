# Thiết kế: docs/TEST-DESIGN.md. Bài prethreading: K luồng tạo sẵn, cùng accept() một listener.
import os
import select
import time

from njlib import BLOCKED, LIMIT, WA, Fail, args, group, sample, timeout
from suites import full_duplex


def threads(ctx):
    """Số luồng của tiến trình server (đếm /proc/<pid>/task)."""
    pid = ctx.server.proc.pid
    try:
        return len(os.listdir(f"/proc/{pid}/task"))
    except OSError:
        raise Fail(WA, "không đọc được số luồng của server (server đã thoát?)")


def welcome_index(line, K=None):
    if not line.startswith("WELCOME ") or not line[8:].isdigit() or str(int(line[8:])) != line[8:]:
        raise Fail(WA, f"mong đợi 'WELCOME <số>', nhận được {line!r}")
    i = int(line[8:])
    if K is not None and not 1 <= i <= K:
        raise Fail(WA, f"số thứ tự luồng {i} nằm ngoài 1..{K}: mỗi luồng phải có số của riêng nó (1..K)")
    return i


def join(ctx, K, name=None, timeout=2.0):
    """Kết nối và đọc dòng chào. Trả về (conn, index)."""
    c = ctx.connect(name=name)
    return c, welcome_index(c.recv_line(timeout=timeout, expecting="WELCOME <i>"), K)


def expect_waiting(c, duration=0.4):
    """Client này chưa được phục vụ: không nhận được byte nào trong `duration` giây."""
    c.expect_silence(duration)


def first_ready(conns, timeout=2.0):
    """Trả về client đầu tiên có dữ liệu để đọc, hoặc None."""
    r, _, _ = select.select([c.sock for c in conns], [], [], timeout)
    for c in conns:
        if c.sock in r:
            return c
    return None


def echo(c, data, timeout=3.0):
    c.send(data)
    c.expect_bytes(data, timeout=timeout)


# ---------------- sample ----------------

@sample
@args("{port}", "2")
def test_two_workers_third_waits(ctx):
    """K = 2: A, B được chào ngay bằng hai số khác nhau; C phải chờ tới khi A đóng, rồi nhận đúng số của A"""
    a, ia = join(ctx, 2, "A")
    b, ib = join(ctx, 2, "B")
    if ia == ib:
        raise Fail(WA, f"hai client đang phục vụ cùng lúc nhưng cùng nhận WELCOME {ia}")
    c = ctx.connect(name="C")
    with ctx.verdict(LIMIT):
        expect_waiting(c)
    echo(a, b"hi\n")
    a.close()
    got = welcome_index(c.recv_line(timeout=2.0, expecting="WELCOME <i>"), 2)
    if got != ia:
        raise Fail(WA, f"luồng {ia} vừa rảnh nhưng C nhận WELCOME {got}")
    echo(c, b"xin chao\n")


@sample
def test_welcome_and_echo(ctx):
    """Một client: nhận 'WELCOME <i>' rồi echo từng byte"""
    c, i = join(ctx, 4)
    echo(c, b"hello\n")
    echo(c, b"abc")
    echo(c, b"\n\n")


# ---------------- basic ----------------

@group("basic")
def test_welcome_line_exact(ctx):
    """Dòng chào đúng dạng 'WELCOME <i>\\n' và không có byte thừa trước khi client gửi gì"""
    c = ctx.connect()
    line = c.recv_line(timeout=2.0)
    welcome_index(line, 4)
    c.expect_silence(0.3)


@group("basic")
def test_binary_all_bytes(ctx):
    """Echo đủ 256 giá trị byte, kể cả 0x00 (không dùng strlen)"""
    c, _ = join(ctx, 4)
    echo(c, bytes(range(256)))
    echo(c, b"\x00\x00\x00")
    echo(c, bytes(range(255, -1, -1)))


@group("basic")
def test_echo_is_exact_no_extras(ctx):
    """Server không thêm '\\n' hay chữ nào vào dữ liệu: gửi 'a', 'bc' thì nhận đúng 'a', 'bc'"""
    c, _ = join(ctx, 4)
    c.send(b"a")
    c.expect_bytes(b"a")
    c.send(b"bc")
    c.expect_bytes(b"bc")
    c.expect_silence(0.3)


@group("basic")
def test_many_messages_one_client(ctx):
    """100 lượt gửi-nhận trên cùng một kết nối (luồng phải quay lại recv sau mỗi lần, không dừng sau lần đầu)"""
    c, _ = join(ctx, 4)
    for i in range(100):
        echo(c, f"tin so {i}\n".encode())


@group("basic")
@args("{port}", "1")
def test_one_worker_serves_clients_in_turn(ctx):
    """K = 1: 6 client lần lượt vào-ra, đều nhận WELCOME 1 (luồng quay lại accept sau mỗi client)"""
    for k in range(6):
        c, i = join(ctx, 1, f"c{k}")
        if i != 1:
            raise Fail(WA, f"K = 1 nhưng nhận WELCOME {i}")
        echo(c, f"lan {k}\n".encode())
        c.close()


@group("basic")
@args("{port}", "1")
def test_k1_second_client_waits(ctx):
    """K = 1: client thứ hai không được chào trong lúc client thứ nhất còn kết nối"""
    a, _ = join(ctx, 1, "A")
    b = ctx.connect(name="B")
    with ctx.verdict(LIMIT):
        expect_waiting(b, 0.6)
    echo(a, b"van song\n")
    a.close()
    got = welcome_index(b.recv_line(timeout=2.0), 1)
    if got != 1:
        raise Fail(WA, f"nhận WELCOME {got}, mong đợi WELCOME 1")


@group("basic")
def test_server_closes_after_client_leaves(ctx):
    """Client shutdown chiều gửi: server trả hết dữ liệu đã nhận rồi đóng kết nối"""
    c, _ = join(ctx, 4)
    c.send(b"du lieu cuoi\n")
    c.shutdown_write()
    c.expect_bytes(b"du lieu cuoi\n")
    c.expect_closed()


# ---------------- edge ----------------

@group("edge")
@args("{port}", "32")
@timeout(20)
def test_k32_all_served_then_33rd_waits(ctx):
    """K = 32 (lớn nhất): 32 client cùng lúc nhận 32 số khác nhau 1..32 và echo riêng; client thứ 33 chờ, rồi được phục vụ"""
    cs, seen = [], set()
    for k in range(32):
        c, i = join(ctx, 32, f"c{k}")
        cs.append(c)
        seen.add(i)
    if seen != set(range(1, 33)):
        raise Fail(WA, f"32 client đồng thời phải nhận đủ các số 1..32, nhận {sorted(seen)}")
    for k, c in enumerate(cs):
        echo(c, f"rieng {k}\n".encode())
    extra = ctx.connect(name="c33")
    with ctx.verdict(LIMIT):
        expect_waiting(extra, 0.5)
    cs[5].close()
    welcome_index(extra.recv_line(timeout=2.0), 32)


@group("edge")
@args("{port}", "2")
@timeout(20)
def test_ten_waiting_all_served_eventually(ctx):
    """K = 2, 12 client: 10 người chờ trong hàng đợi; mỗi lần một người rời đi thì đúng một người chờ được chào"""
    active = [join(ctx, 2, "A")[0], join(ctx, 2, "B")[0]]
    waiting = [ctx.connect(name=f"w{k}") for k in range(10)]
    for w in waiting:
        w.expect_silence(0.02)
    served = 0
    while waiting:
        leaving = active.pop(0)
        leaving.close()
        nxt = first_ready(waiting, timeout=2.0)
        if nxt is None:
            raise Fail(WA, f"đã có {served} client được phục vụ nhưng còn {len(waiting)} người chờ mãi dù luồng đã rảnh")
        welcome_index(nxt.recv_line(timeout=1.0), 2)
        waiting.remove(nxt)
        active.append(nxt)
        served += 1


@group("edge")
@args("{port}", "1")
def test_data_sent_while_waiting_is_echoed_later(ctx):
    """K = 1: client chờ gửi 'queued' khi chưa được phục vụ; sau WELCOME nhận lại đúng 'queued' (không mất, không lẫn)"""
    a, _ = join(ctx, 1, "A")
    b = ctx.connect(name="B")
    b.send(b"queued\n")
    time.sleep(0.3)
    a.close()
    welcome_index(b.recv_line(timeout=2.0), 1)
    b.expect_bytes(b"queued\n")
    echo(b, b"va van song\n")


@group("edge")
@args("{port}", "1")
def test_waiting_client_leaves_before_service(ctx):
    """K = 1: B đóng kết nối trong lúc đang chờ; C đến sau vẫn được phục vụ, server không thoát"""
    a, _ = join(ctx, 1, "A")
    b = ctx.connect(name="B")
    time.sleep(0.2)
    b.close()
    c = ctx.connect(name="C")
    time.sleep(0.2)
    a.close()
    welcome_index(c.recv_line(timeout=3.0), 1)
    echo(c, b"toi day\n")
    ctx.expect_alive("sau khi client chờ bỏ đi")


@group("edge")
@args("{port}", "1")
def test_threads_k1(ctx):
    """K = 1: ngay khi khởi động (chưa client nào) tiến trình có đúng 2 luồng (chính + 1)"""
    time.sleep(0.3)
    n = threads(ctx)
    if n != 2:
        raise Fail(WA, f"K = 1 nhưng tiến trình có {n} luồng, mong đợi 2 (luồng chính + 1 luồng tạo sẵn)")


@group("edge")
def test_threads_k4(ctx):
    """K = 4: chưa client nào mà đã có đúng 5 luồng (tạo sẵn trước khi client đến)"""
    time.sleep(0.3)
    n = threads(ctx)
    if n != 5:
        raise Fail(WA, f"K = 4 nhưng tiến trình có {n} luồng, mong đợi 5 (luồng chính + 4 luồng tạo sẵn)")


@group("edge")
@args("{port}", "32")
def test_threads_k32(ctx):
    """K = 32: đúng 33 luồng khi mới khởi động"""
    time.sleep(0.5)
    n = threads(ctx)
    if n != 33:
        raise Fail(WA, f"K = 32 nhưng tiến trình có {n} luồng, mong đợi 33")


@group("edge")
def test_thread_count_stays_constant_with_clients(ctx):
    """K = 4: kết nối 4 client rồi thêm 3 người chờ: số luồng vẫn là 5 (không tạo luồng khi có client)"""
    cs = [join(ctx, 4, f"c{k}")[0] for k in range(4)]
    waiting = [ctx.connect(name=f"w{k}") for k in range(3)]
    time.sleep(0.4)
    n = threads(ctx)
    if n != 5:
        raise Fail(WA, f"đang có 4 client phục vụ + 3 chờ nhưng tiến trình có {n} luồng, mong đợi đúng 5")
    for w in waiting:
        w.expect_silence(0.02)
    del cs


# ---------------- stream ----------------

@group("stream")
def test_byte_by_byte(ctx):
    """Gửi từng byte một: echo đúng từng byte"""
    c, _ = join(ctx, 4)
    for b in b"tung byte mot\n":
        c.send(bytes([b]))
        c.expect_bytes(bytes([b]))


@group("stream")
def test_random_fragments(ctx):
    """20 KB cắt thành mảnh ngẫu nhiên 1–97 byte, echo khớp tổng thể"""
    rng = ctx.rng
    c, _ = join(ctx, 4)
    data = bytes(rng.randrange(256) for _ in range(20000))
    i = 0
    while i < len(data):
        n = rng.randint(1, 97)
        c.send(data[i:i + n])
        i += n
    c.expect_bytes(data, timeout=5.0)


@group("stream")
@timeout(15)
def test_full_duplex_1mb(ctx):
    """1 MB gửi không chờ, đọc chậm (bộ đệm gửi của server đầy): phải gửi tiếp đủ, không bỏ client"""
    c, _ = join(ctx, 4)
    data = os.urandom(1 << 20)
    got = full_duplex(c, data, 5.0, read_size=4096)
    if got != data:
        k = next((i for i in range(min(len(got), len(data))) if got[i] != data[i]), min(len(got), len(data)))
        raise Fail(WA, f"nhận {len(got)}/{len(data)} byte, sai/thiếu từ byte {k}")


@group("stream")
@timeout(15)
def test_1mb_burst_one_send(ctx):
    """1 MB dồn trong một lần gửi, đọc lại đủ 1 MB"""
    c, _ = join(ctx, 4)
    data = os.urandom(1 << 20)
    got = full_duplex(c, data, 5.0)
    if got != data:
        raise Fail(WA, f"nhận {len(got)}/{len(data)} byte")


# ---------------- robust ----------------

@group("robust")
@args("{port}", "2")
def test_reset_frees_the_worker(ctx):
    """Client RST khi đang rảnh (đã nhận hết dữ liệu): luồng quay lại accept, hai client mới vẫn được phục vụ"""
    a, _ = join(ctx, 2, "A")
    b, _ = join(ctx, 2, "B")
    echo(a, b"x\n")
    echo(b, b"y\n")
    a.reset()
    b.reset()
    time.sleep(0.3)
    ctx.expect_alive("sau client RST")
    join(ctx, 2, "C")
    join(ctx, 2, "D")


@group("robust")
@args("{port}", "2")
def test_half_close_frees_the_worker(ctx):
    """Client chỉ shutdown chiều gửi rồi đọc hết: luồng được giải phóng (client thứ ba được chào)"""
    a, _ = join(ctx, 2, "A")
    b, _ = join(ctx, 2, "B")
    a.send(b"abc\n")
    a.shutdown_write()
    a.expect_bytes(b"abc\n")
    a.expect_closed()
    c = ctx.connect(name="C")
    welcome_index(c.recv_line(timeout=2.0), 2)
    echo(b, b"van tot\n")


@group("robust")
@args("{port}", "1")
def test_connect_then_close_without_data(ctx):
    """Client kết nối rồi đóng ngay, không gửi gì: luồng quay lại accept, client sau vẫn được chào"""
    for k in range(5):
        c = ctx.connect(name=f"c{k}")
        c.recv_line(timeout=2.0)
        c.close()
    d, i = join(ctx, 1, "cuoi")
    echo(d, b"ok\n")


# ---------------- concurrency ----------------

@group("concurrency")
@args("{port}", "8")
@timeout(20)
def test_eight_clients_distinct_indices_and_private_echo(ctx):
    """K = 8: tám client cùng lúc nhận 8 số khác nhau 1..8; mỗi client echo đúng dữ liệu của riêng mình, đan xen"""
    cs = [join(ctx, 8, f"c{k}") for k in range(8)]
    seen = {i for _, i in cs}
    if seen != set(range(1, 9)):
        raise Fail(WA, f"8 client đồng thời phải nhận đủ các số 1..8, nhận {sorted(i for _, i in cs)}")
    rng = ctx.rng
    for r in range(20):
        payloads = [bytes([k]) * rng.randint(1, 500) for k in range(8)]
        for (c, _), p in zip(cs, payloads):
            c.send(p)
        for (c, _), p in zip(cs, payloads):
            c.expect_bytes(p, timeout=3.0)


@group("concurrency")
@args("{port}", "3")
def test_idle_client_does_not_block_other_workers(ctx):
    """K = 3: một client chiếm luồng và im lặng; hai luồng còn lại vẫn phục vụ nhanh"""
    idle, _ = join(ctx, 3, "im-lang")
    with ctx.verdict(BLOCKED):
        b, _ = join(ctx, 3, "B", timeout=0.8)
        b.send(b"B day\n")
        b.expect_bytes(b"B day\n", timeout=0.8)
        c, _ = join(ctx, 3, "C", timeout=0.8)
        echo(c, b"C day\n", timeout=0.8)
    echo(idle, b"A day\n")


@group("concurrency")
@args("{port}", "3")
@timeout(20)
def test_slow_reader_blocks_only_its_worker(ctx):
    """K = 3: một client dồn dữ liệu mà không đọc (luồng của nó bị chặn ở send); hai luồng kia vẫn phục vụ"""
    lazy = ctx.connect(name="luoi", rcvbuf=4096)
    welcome_index(lazy.recv_line(timeout=2.0), 3)
    lazy.sock.setblocking(False)
    chunk = b"x" * 65536
    sent, t0 = 0, time.monotonic()
    while time.monotonic() - t0 < 1.5 and sent < (6 << 20):
        try:
            sent += lazy.sock.send(chunk)
        except BlockingIOError:
            time.sleep(0.02)
    lazy.sock.setblocking(True)
    with ctx.verdict(BLOCKED):
        b, _ = join(ctx, 3, "B", timeout=1.0)
        echo(b, b"van phuc vu\n", timeout=1.0)
        c, _ = join(ctx, 3, "C", timeout=1.0)
        echo(c, b"con nua\n", timeout=1.0)


# ---------------- stress ----------------

@group("stress")
@timeout(40)
def test_300_clients_fd_leak(ctx):
    """300 client lần lượt vào-ra (K = 4): luồng sống mãi nên quên close(fd) là hết 256 fd. Số luồng vẫn là 5"""
    for k in range(300):
        c, _ = join(ctx, 4, f"c{k}")
        echo(c, f"lan {k}\n".encode(), timeout=2.0)
        c.close()
    n = threads(ctx)
    if n != 5:
        raise Fail(WA, f"sau 300 client tiến trình có {n} luồng, mong đợi đúng 5")


@group("stress")
@args("{port}", "5")
@timeout(60)
def test_waves_of_clients_beyond_k(ctx):
    """K = 5, 6 đợt, mỗi đợt 40 client cùng kết nối (35 người chờ): mọi client đều được phục vụ đủ một lần; số luồng vẫn là 6"""
    rng = ctx.rng
    for w in range(6):
        pending = [ctx.connect(name=f"w{w}c{k}") for k in range(40)]
        active, done = [], 0
        while pending or active:
            # luồng rảnh thì có client chờ được chào
            ready = first_ready(pending, timeout=0.05) if pending else None
            if ready is not None:
                welcome_index(ready.recv_line(timeout=1.0), 5)
                pending.remove(ready)
                active.append(ready)
            if len(active) >= 5 or (not pending and active):
                c = active.pop(0)
                msg = bytes(rng.randrange(256) for _ in range(rng.randint(1, 3000)))
                echo(c, msg, timeout=3.0)
                ctx.close_quietly(c)
                done += 1
            elif ready is None and pending and not active:
                raise Fail(WA, f"đợt {w + 1}: còn {len(pending)} client chờ nhưng không luồng nào chào (luồng đã thoát?)")
        if done != 40:
            raise Fail(WA, f"đợt {w + 1}: chỉ phục vụ {done}/40 client")
    n = threads(ctx)
    if n != 6:
        raise Fail(WA, f"sau các đợt tiến trình có {n} luồng, mong đợi đúng 6")


@group("stress")
@args("{port}", "16")
@timeout(30)
def test_sixteen_clients_parallel_flood(ctx):
    """K = 16: 16 client cùng lúc, mỗi client echo 256 KB ngẫu nhiên (gửi-đọc xen kẽ)"""
    cs = [join(ctx, 16, f"c{k}") for k in range(16)]
    blobs = [os.urandom(256 * 1024) for _ in cs]
    step = 8192
    for off in range(0, 256 * 1024, step):
        for (c, _), blob in zip(cs, blobs):
            c.send(blob[off:off + step])
        for (c, _), blob in zip(cs, blobs):
            c.expect_bytes(blob[off:off + step], timeout=5.0)
