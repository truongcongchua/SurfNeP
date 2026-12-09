# Thiết kế: docs/TEST-DESIGN.md
import os
import time

from njlib import WA, Fail, cases, group, sample, timeout

MAX_BLOB = 65536
MAX_NAMES = 100

# Kho dùng chung giữa các client TRONG MỘT TEST; mỗi test chạy một server mới nên mô hình khởi tạo lại mỗi test.


class Model:
    def __init__(self):
        self.d = {}

    def put(self, name, blob):
        """Trả (yêu cầu, phản hồi mong đợi)."""
        req = b"PUT %s %d\n" % (name.encode(), len(blob)) + blob
        if name not in self.d and len(self.d) >= MAX_NAMES:
            return req, b"409 STORAGE_FULL\n"
        self.d[name] = blob
        return req, b"200 OK\n"

    def get(self, name):
        req = b"GET %s\n" % name.encode()
        if name not in self.d:
            return req, b"404 NOT_FOUND\n"
        blob = self.d[name]
        return req, b"200 %d\n" % len(blob) + blob


def rand_blob(rng, n):
    kind = rng.randrange(4)
    if kind == 0:
        return bytes(rng.randrange(256) for _ in range(n))
    if kind == 1:
        return bytes(rng.choice(b"\n\r\x00 ") for _ in range(n))
    if kind == 2:
        pat = b"GET a\nPUT b 3\nxyz\nQUIT\n"
        return (pat * (n // len(pat) + 1))[:n]
    return bytes(rng.choice(b"abcXYZ01\n") for _ in range(n))


def do_put(c, m, name, blob):
    req, rep = m.put(name, blob)
    c.send(req)
    c.expect_bytes(rep, timeout=2)


def do_get(c, m, name, timeout_=2):
    req, rep = m.get(name)
    c.send(req)
    c.expect_bytes(rep, timeout=timeout_)


@sample
def test_example(ctx):
    """Ví dụ trong đề: PUT, GET, khối rỗng, 404, QUIT"""
    c = ctx.connect()
    c.send(b"PUT a.txt 5\nhello")
    c.expect_bytes(b"200 OK\n")
    c.send(b"GET a.txt\n")
    c.expect_bytes(b"200 5\nhello")
    c.send(b"PUT e 0\n")
    c.expect_bytes(b"200 OK\n")
    c.send(b"GET e\n")
    c.expect_bytes(b"200 0\n")
    c.send(b"GET zzz\n")
    c.expect_bytes(b"404 NOT_FOUND\n")
    c.send(b"QUIT\n")
    c.expect_bytes(b"200 BYE\n")
    c.expect_closed(timeout=1.5)


@sample
def test_store_shared_between_clients(ctx):
    """Kho dùng chung: client B thấy dữ liệu client A đã lưu"""
    a = ctx.connect(name="A")
    a.send(b"PUT k 3\nabc")
    a.expect_bytes(b"200 OK\n")
    a.send(b"QUIT\n")
    a.expect_bytes(b"200 BYE\n")
    a.expect_closed(timeout=1.5)
    b = ctx.connect(name="B")
    b.send(b"GET k\n")
    b.expect_bytes(b"200 3\nabc")


# ---------------- basic ----------------

@group("basic")
def test_overwrite(ctx):
    """Ghi đè: tên đã có đổi sang khối mới (dài hơn, ngắn hơn, rỗng)"""
    c = ctx.connect()
    m = Model()
    for blob in [b"mot", b"hai hai hai hai", b"3", b"", b"cuoi"]:
        do_put(c, m, "x", blob)
        do_get(c, m, "x")


@group("basic")
def test_many_names(ctx):
    """20 tên khác nhau độc lập, đọc lại theo thứ tự đảo"""
    c = ctx.connect()
    m = Model()
    for i in range(20):
        do_put(c, m, f"file{i}", f"noi dung {i}\n".encode() * (i + 1))
    for i in reversed(range(20)):
        do_get(c, m, f"file{i}")


@group("basic")
def test_name_charset(ctx):
    """Tên hợp lệ: chữ hoa, chữ thường, số, '.', '_', '-' và tên dài đúng 32 ký tự"""
    c = ctx.connect()
    m = Model()
    for name in ["A", "z", "0", ".", "_", "-", "a.b_c-D9", "x" * 32, "Aa0._-" * 5 + "ab"]:
        do_put(c, m, name, name.encode())
        do_get(c, m, name)


@group("basic")
def test_names_case_sensitive(ctx):
    """Tên phân biệt hoa thường: 'abc', 'ABC', 'Abc' là ba khối khác nhau"""
    c = ctx.connect()
    m = Model()
    for name in ["abc", "ABC", "Abc"]:
        do_put(c, m, name, name.encode() * 3)
    for name in ["abc", "ABC", "Abc"]:
        do_get(c, m, name)


@group("basic")
def test_get_before_put(ctx):
    """GET một tên chưa có là 404; sau PUT thì có; tên khác vẫn 404"""
    c = ctx.connect()
    m = Model()
    do_get(c, m, "chua")
    do_put(c, m, "chua", b"co roi")
    do_get(c, m, "chua")
    do_get(c, m, "chu")
    do_get(c, m, "chuaa")


@group("basic")
def test_persist_across_many_clients(ctx):
    """Mỗi client trong 6 client lần lượt ghi một tên và đọc lại mọi tên của các client trước"""
    m = Model()
    for i in range(6):
        c = ctx.connect(name=f"C{i}")
        do_put(c, m, f"n{i}", os.urandom(50 + i))
        for j in range(i + 1):
            do_get(c, m, f"n{j}")
        c.close()
        ctx.close_quietly(c)


@group("basic")
@cases(b"\n", b"FOO\n", b"GET\n", b"GET a b\n", b"get a\n", b"Get a\n", b"QUIT x\n", b"quit\n", b"GET a/b\n",
       b"GET a b c d\n", b"GET " + b"x" * 33 + b"\n", b"PUTX a 3\n", b" GET a\n", b"GET a \n", b"GET a\t\n",
       b"GET \xc3\xa1\n", b"HELLO WORLD\n", b"GET a\rb\n",
       title="Lệnh sai {0!r}: 400, giữ kết nối")
def test_bad_command_keeps_connection(ctx, line):
    c = ctx.connect()
    c.send(line)
    c.expect_bytes(b"400 BAD_REQUEST\n")
    c.send(b"PUT ok 2\nhi")
    c.expect_bytes(b"200 OK\n")
    c.send(b"GET ok\n")
    c.expect_bytes(b"200 2\nhi")


@group("basic")
def test_crlf_command_lines(ctx):
    """Dòng lệnh kết thúc bằng \\r\\n: bỏ \\r, dữ liệu (kể cả \\r\\n ở trong) giữ nguyên"""
    c = ctx.connect()
    c.send(b"PUT k 4\r\n\r\n\r\n")
    c.expect_bytes(b"200 OK\n")
    c.send(b"GET k\r\n")
    c.expect_bytes(b"200 4\n\r\n\r\n")
    c.send(b"QUIT\r\n")
    c.expect_bytes(b"200 BYE\n")


# ---------------- edge ----------------

@group("edge")
@cases(0, 1, 2, 255, 256, 1023, 1024, 1025, 4095, 4096, 4097, 8191, 8192, 8193, 30000, 65535, 65536,
       title="Khối {0} byte")
def test_blob_sizes(ctx, n):
    c = ctx.connect()
    m = Model()
    do_put(c, m, "blob", os.urandom(n))
    do_get(c, m, "blob", timeout_=3)


@group("edge")
@cases(b"PUT a\n", b"PUT\n", b"PUT a 5 6\n", b"PUT a x\n", b"PUT a -1\n", b"PUT a 1x\n", b"PUT a 65537\n",
       b"PUT a 100000\n", b"PUT a 1000000\n", b"PUT a 4294967297\n", b"PUT a 99999999999999999999\n", b"PUT a \n",
       b"PUT bad/name 3\n", b"PUT a/b 3\n", b"PUT " + b"x" * 33 + b" 3\n", b"PUT  a 3\n", b"PUT a +3\n", b"PUT a 3.0\n",
       b"PUT \n", b"PUT a 0x10\n", b"PUT a 0000005\n",
       title="Dòng PUT sai {0!r}: 400 rồi đóng kết nối")
def test_bad_put_closes(ctx, line):
    a = ctx.connect(name="A")
    a.send(line + b"abc\nGET zz\n")
    a.expect_bytes(b"400 BAD_REQUEST\n")
    a.expect_closed(timeout=1.5)
    b = ctx.connect(name="B")
    b.send(b"PUT a 2\nok")
    b.expect_bytes(b"200 OK\n")
    b.send(b"GET a\n")
    b.expect_bytes(b"200 2\nok")


@group("edge")
def test_bad_put_does_not_change_store(ctx):
    """PUT sai (n quá lớn) không làm mất giá trị cũ của tên đó"""
    m = Model()
    a = ctx.connect(name="A")
    do_put(a, m, "giu", b"gia tri cu")
    a.send(b"PUT giu 70000\n")
    a.expect_bytes(b"400 BAD_REQUEST\n")
    a.expect_closed(timeout=1.5)
    b = ctx.connect(name="B")
    do_get(b, m, "giu")


@group("edge")
def test_blob_looks_like_commands(ctx):
    """Khối dữ liệu chứa các dòng giống lệnh (GET, PUT, QUIT, dòng trống): lưu và trả lại nguyên vẹn"""
    c = ctx.connect()
    m = Model()
    blob = b"GET a\nPUT b 3\nxyz\nQUIT\n\n\nFOO\r\n200 OK\n"
    do_put(c, m, "lenh", blob)
    do_get(c, m, "lenh")
    do_get(c, m, "a")
    do_get(c, m, "b")
    c.send(b"QUIT\n")
    c.expect_bytes(b"200 BYE\n")
    c.expect_closed(timeout=1.5)


@group("edge")
def test_blob_with_zero_and_all_bytes(ctx):
    """Khối chứa đủ 256 giá trị byte (kể cả 0x00, '\\n', '\\r')"""
    c = ctx.connect()
    m = Model()
    do_put(c, m, "bytes", bytes(range(256)) * 20)
    do_get(c, m, "bytes", timeout_=3)


@group("edge")
def test_blob_ends_with_newline_and_cr(ctx):
    """Khối kết thúc bằng '\\n', '\\r\\n', hoặc chỉ gồm '\\n': không bị cắt mất byte cuối"""
    c = ctx.connect()
    m = Model()
    for blob in [b"abc\n", b"abc\r\n", b"\n", b"\r", b"\x00", b"\n\n\n"]:
        do_put(c, m, "e", blob)
        do_get(c, m, "e")


@group("edge")
def test_empty_blob_then_command(ctx):
    """n = 0: ngay sau dòng PUT là lệnh kế tiếp, không có byte dữ liệu nào bị nuốt"""
    c = ctx.connect()
    c.send(b"PUT e 0\nGET e\nGET e\nPUT f 1\nZGET f\n")
    c.expect_bytes(b"200 OK\n200 0\n200 0\n200 OK\n200 1\nZ")


@group("edge")
def test_storage_full(ctx):
    """Kho đủ 100 tên: PUT tên mới -> 409 và phải đọc hết dữ liệu; PUT ghi đè và GET vẫn hoạt động; không lưu tên bị từ chối"""
    c = ctx.connect()
    m = Model()
    for i in range(MAX_NAMES):
        do_put(c, m, f"n{i}", f"v{i}".encode())
    blob = b"GET n0\nQUIT\n" * 50  # nếu không bị tiêu thụ sẽ bị hiểu thành lệnh
    do_put(c, m, "moi", blob)
    do_get(c, m, "moi")
    do_put(c, m, "n5", b"ghi de khi day")
    do_get(c, m, "n5")
    do_put(c, m, "n99", b"")
    do_get(c, m, "n99")
    do_get(c, m, "n0")


@group("edge")
def test_storage_full_big_rejected_blob(ctx):
    """Kho đầy, PUT tên mới 65536 byte chứa dòng giống lệnh: vẫn tiêu thụ đủ rồi mới trả 409"""
    c = ctx.connect()
    m = Model()
    for i in range(MAX_NAMES):
        do_put(c, m, f"n{i}", b"x")
    blob = (b"GET n1\n" * 10000)[:65536]
    do_put(c, m, "tran", blob)
    do_get(c, m, "n1")
    do_get(c, m, "tran")


@group("edge")
def test_hundred_names_exactly(ctx):
    """Đúng 100 tên được lưu hết, đọc lại đủ (không giới hạn nhỏ hơn)"""
    c = ctx.connect()
    m = Model()
    for i in range(MAX_NAMES):
        do_put(c, m, f"ten-{i:03d}", os.urandom(1 + i))
    for i in range(MAX_NAMES):
        do_get(c, m, f"ten-{i:03d}")


# ---------------- stream ----------------

@group("stream")
def test_everything_byte_by_byte(ctx):
    """Lệnh và dữ liệu gửi từng byte một"""
    c = ctx.connect()
    m = Model()
    req1, rep1 = m.put("tb", b"abc\nGET x\n\x00z")
    req2, rep2 = m.get("tb")
    c.send_slowly(req1 + req2, chunk=1, delay=0.004)
    c.expect_bytes(rep1 + rep2, timeout=3)


@group("stream")
def test_body_after_delay(ctx):
    """Dòng PUT đến trước, dữ liệu đến sau 0.3 giây: server chưa trả lời, rồi trả 200 OK"""
    c = ctx.connect()
    c.send(b"PUT d 6\n")
    c.expect_silence(0.3)
    c.send(b"abc")
    c.expect_silence(0.15)
    c.send(b"def")
    c.expect_bytes(b"200 OK\n")
    c.send(b"GET d\n")
    c.expect_bytes(b"200 6\nabcdef")


@group("stream")
def test_header_split_in_the_middle(ctx):
    """Dòng PUT bị cắt trong tên và trong con số n"""
    c = ctx.connect()
    for part in [b"PU", b"T lo", b"ng 1", b"2\nabcdefghij", b"kl"]:
        c.send(part)
        time.sleep(0.05)
    c.expect_bytes(b"200 OK\n")
    c.send(b"GET long\n")
    c.expect_bytes(b"200 12\nabcdefghijkl")


@group("stream")
def test_header_body_next_command_coalesced(ctx):
    """Một lần gửi chứa: PUT + dữ liệu + GET + PUT + dữ liệu + GET + QUIT"""
    c = ctx.connect()
    m = Model()
    parts = [m.put("a", b"1\n2\n"), m.get("a"), m.put("b", b"GET a\n"), m.get("b"), m.get("a")]
    c.send(b"".join(p[0] for p in parts) + b"QUIT\n")
    c.expect_bytes(b"".join(p[1] for p in parts) + b"200 BYE\n")
    c.expect_closed(timeout=1.5)


@group("stream")
def test_body_split_at_header_boundary(ctx):
    """Lần gửi 1 gồm dòng PUT và 2 byte đầu của dữ liệu; lần gửi 2 là phần còn lại và lệnh GET"""
    c = ctx.connect()
    c.send(b"PUT s 6\nab")
    time.sleep(0.1)
    c.send(b"cdefGET s\n")
    c.expect_bytes(b"200 OK\n200 6\nabcdef")


@group("stream")
def test_random_fragments_vs_model(ctx):
    """150 thao tác ngẫu nhiên (PUT/GET/sai cú pháp) cắt thành mảnh ngẫu nhiên 1-25 byte, so với mô hình"""
    rng = ctx.rng
    m = Model()
    names = [f"f{i}" for i in range(8)]
    req, rep = b"", b""
    for _ in range(150):
        r = rng.random()
        if r < 0.45:
            q, a = m.put(rng.choice(names), rand_blob(rng, rng.choice([0, 1, 5, 40, 300, 2000])))
        elif r < 0.9:
            q, a = m.get(rng.choice(names))
        else:
            q, a = b"NOPE %d\n" % rng.randrange(100), b"400 BAD_REQUEST\n"
        req += q
        rep += a
    c = ctx.connect()
    c.send_chunks(req, rng, 1, 25, delay=0)
    c.expect_bytes(rep, timeout=5)


@group("stream")
def test_big_blob_slow_chunks(ctx):
    """Khối 65536 byte đến thành mảnh 700 byte có độ trễ nhỏ"""
    c = ctx.connect()
    m = Model()
    req, rep = m.put("big", os.urandom(65536))
    for i in range(0, len(req), 700):
        c.send(req[i:i + 700])
        time.sleep(0.001)
    c.expect_bytes(rep, timeout=4)
    do_get(c, m, "big", timeout_=4)


# ---------------- robust ----------------

@group("robust")
def test_close_mid_body_not_stored(ctx):
    """Client gửi PUT 100 byte nhưng chỉ gửi 40 byte rồi đóng: khối không được lưu, giá trị cũ giữ nguyên"""
    m = Model()
    a = ctx.connect(name="A")
    do_put(a, m, "k", b"cu")
    a.send(b"PUT k 100\n" + b"y" * 40)
    a.shutdown_write()
    a.expect_closed(timeout=1.5)
    b = ctx.connect(name="B")
    do_get(b, m, "k")
    b.send(b"PUT khac 100\n" + b"z" * 99)
    b.shutdown_write()
    b.expect_closed(timeout=1.5)
    c = ctx.connect(name="C")
    c.send(b"GET khac\n")
    c.expect_bytes(b"404 NOT_FOUND\n")


@group("robust")
def test_partial_command_then_close(ctx):
    """Dòng lệnh dở dang (chưa có \\n) rồi đóng: không trả lời; client sau không bị ảnh hưởng"""
    a = ctx.connect(name="A")
    a.send(b"PUT ab")
    a.shutdown_write()
    a.expect_closed(timeout=1.5)
    b = ctx.connect(name="B")
    b.send(b"GET ab\n")
    b.expect_bytes(b"404 NOT_FOUND\n")


@group("robust")
def test_leftover_does_not_leak(ctx):
    """Client A bỏ dở khối dữ liệu có chứa 'GET leak\\n', rồi RST; client B không bị ảnh hưởng và không thấy dữ liệu của A"""
    a = ctx.connect(name="A")
    a.send(b"PUT leak 50\nGET leak\nGET leak\n")
    time.sleep(0.1)
    a.reset()
    b = ctx.connect(name="B")
    b.send(b"GET leak\nPUT x 1\nq")
    b.expect_bytes(b"404 NOT_FOUND\n200 OK\n")


@group("robust")
def test_half_close_after_commands(ctx):
    """Gửi PUT + GET rồi shutdown(SHUT_WR): nhận đủ phản hồi rồi server đóng"""
    c = ctx.connect()
    c.send(b"PUT h 3\nabcGET h\n")
    c.shutdown_write()
    got = c.recv_all_until_close(timeout=2)
    if got != b"200 OK\n200 3\nabc":
        raise Fail(WA, f"nhận {got!r}")


@group("robust")
def test_connect_close_silently(ctx):
    """Kết nối rồi đóng không gửi gì, 5 lần, rồi vẫn phục vụ bình thường"""
    for i in range(5):
        ctx.connect(name=f"S{i}").close()
    c = ctx.connect(name="that")
    c.send(b"GET khong\n")
    c.expect_bytes(b"404 NOT_FOUND\n")


@group("robust")
def test_reset_after_replies(ctx):
    """Client RST sau khi đã đọc hết phản hồi: client kế vẫn thấy dữ liệu đã lưu"""
    m = Model()
    a = ctx.connect(name="A")
    do_put(a, m, "r", os.urandom(1000))
    a.reset()
    b = ctx.connect(name="B")
    do_get(b, m, "r")


# ---------------- stress ----------------

@group("stress")
@timeout(20)
def test_random_vs_model_many_clients(ctx):
    """12 client lần lượt, mỗi client 30 thao tác ngẫu nhiên (khối 0-2000 byte, gồm cả '\\n' '\\0' và dòng giống lệnh)"""
    rng = ctx.rng
    m = Model()
    names = [f"f{i}" for i in range(12)]
    for ci in range(12):
        req, rep = b"", b""
        for _ in range(30):
            if rng.random() < 0.5:
                q, a = m.put(rng.choice(names), rand_blob(rng, rng.choice([0, 1, 7, 100, 1000, 2000])))
            else:
                q, a = m.get(rng.choice(names))
            req += q
            rep += a
        c = ctx.connect(name=f"C{ci}")
        c.send_chunks(req, rng, 1, 3000, delay=0)
        c.expect_bytes(rep, timeout=4)
        c.close()
        ctx.close_quietly(c)


@group("stress")
@timeout(20)
def test_big_blobs_back_to_back(ctx):
    """Mười khối 65536 byte ghi liên tiếp, rồi đọc lại bằng 10 GET dồn trong một lần gửi (650 KB phản hồi)"""
    c = ctx.connect()
    m = Model()
    for i in range(10):
        do_put(c, m, f"B{i}", os.urandom(65536))
    reqs, reps = b"", b""
    for i in range(10):
        q, a = m.get(f"B{i}")
        reqs += q
        reps += a
    c.send(reqs)
    c.expect_bytes(reps, timeout=6)


@group("stress")
@timeout(20)
def test_pipelined_put_flood(ctx):
    """500 PUT/GET nhỏ dồn trong một lần gửi, so với mô hình"""
    rng = ctx.rng
    m = Model()
    req, rep = b"", b""
    for _ in range(500):
        if rng.random() < 0.5:
            q, a = m.put(f"p{rng.randrange(20)}", rand_blob(rng, rng.randint(0, 60)))
        else:
            q, a = m.get(f"p{rng.randrange(20)}")
        req += q
        rep += a
    c = ctx.connect()
    c.send(req)
    c.expect_bytes(rep, timeout=5)


@group("stress")
@timeout(25)
def test_fd_leak_300(ctx):
    """300 client lần lượt (giới hạn 256 file descriptor): mỗi client PUT một khối và GET lại"""
    m = Model()
    for i in range(300):
        c = ctx.connect(name=f"C{i}")
        do_put(c, m, f"n{i % 50}", b"%d" % i)
        do_get(c, m, f"n{i % 50}")
        c.close()
        ctx.close_quietly(c)
    c = ctx.connect(name="cuoi")
    do_get(c, m, "n0")
