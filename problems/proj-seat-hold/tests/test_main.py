# Thư viện: judge/runner/suite_proj.py, suite_flights.py. Server: ./server <cổng> 32 2 server.log 1797355800 (giữ ghế 2 giây)
import re
import threading
import time

from njlib import WA, Fail, args, group, sample, timeout
from suite_flights import NOW, Catalog, seat_name, vn_day
from suite_proj import HEX32, INT, PC, REST, connect, hello, near_now

HOLD = 2
CODE = re.compile(r"[A-Z0-9]{6}")
PW = "MatKhau123"
HOUR = 3600


def date(offset):
    import datetime
    return (datetime.date(1970, 1, 1) + datetime.timedelta(days=vn_day(NOW) + offset)).isoformat()


def catalog(ctx):
    return Catalog(ctx.read_file("flights.txt"))


def user(ctx, name, conn_name=None):
    """Kết nối + đăng ký + đăng nhập: trả PC đã AUTHENTICATED."""
    c = hello(ctx, conn_name or name)
    c.call("REGISTER", name, f"{name}@example.com", PW, "", code=100)
    c.call("LOGIN", name, PW, want=[INT, name, "0", HEX32])
    return c


def pax(name="Nguyen Van A", seat="", dob="", doc=""):
    return [name, dob, doc, seat, ""]


def book(c, cls, fid, passengers, email="a@example.com", code=101, ret=""):
    """Gửi BOOK. code = 101: trả (head, rows); code khác: kiểm tra mã lỗi."""
    fields = [cls, email, str(fid), ret, str(len(passengers))] + [x for p in passengers for x in p]
    id = c.send("BOOK", *fields)
    if code != 101:
        c.expect_any(id, code)
        return None
    head = c.expect_any(id, 101)
    if len(head) != 5:
        raise Fail(WA, f"RES BOOK phải có 5 trường sau text (n, mã đặt chỗ, order id, tổng tiền, hạn giữ), nhận {head!r}")
    rows = c.expect_rows(id, int(head[0]))
    return head, rows


def order_info(c, oid, code=100):
    return c.call("ORDER", str(oid), code=code, want=[str(oid), "BOOKING", None, INT, INT, CODE] if code == 100 else None)


def seats_of(rows):
    return [r[3] for r in rows]


def free_seats(cat, fid, cls, taken_extra):
    f = cat.by_id[fid]
    return [s for s in f.seats(cls == "BUSINESS") if s not in f.taken and s not in taken_extra]


def align():
    """Chờ tới ngay sau ranh giới giây (còn 0.03 giây lẻ) để hạn giữ ghế (tính theo giây nguyên) rơi đúng HOLD giây sau lúc ta đặt."""
    time.sleep((1.03 - time.time() % 1.0) % 1.0)


def expect_expired_push(c, oid, nid=None, timeout=HOLD + 2.0):
    f = c.expect_push("ORDER", str(oid), "EXPIRED", INT if nid is None else str(nid), REST, timeout=timeout)
    return int(f[2])


# ---------------------------------------------------------------- mẫu
@sample
def test_example_booking(ctx):
    """Ví dụ trong đề: đặt 2 vé chuyến 907 (ghế 10E, 10F còn trống), xem đơn, đơn hết hạn sau 2 giây và nhận PUSH|ORDER"""
    c = user(ctx, "hien01")
    head, rows = book(c, "ECONOMY", 907, [pax("Nguyen Van An", "10F"), pax("Tran Thi Binh")])
    if head[0] != "2" or head[2] != "1" or head[3] != "2020000" or seats_of(rows) != ["10F", "10E"]:
        raise Fail(WA, f"đặt vé: {head!r} {rows!r}")
    order_info(c, 1)
    oid_status = c.call("ORDER", "1", want=["1", "BOOKING", "HOLD", "2020000", INT, CODE])
    expect_expired_push(c, 1, 1)
    c.call("ORDER", "1", want=["1", "BOOKING", "EXPIRED", "2020000", INT, CODE])


@sample
def test_each_error_code(ctx):
    """Mỗi mã lỗi của BOOK: 200, 210, 211, 220, 221, 222, 304, 305, 302"""
    c = connect(ctx)
    c.call("BOOK", code=304)
    c.call("HELLO", "1", "judge", want=["1.0", near_now, "2"])
    c.call("BOOK", code=305)
    c.call("REGISTER", "hien01", "h@example.com", PW, "", code=100)
    c.call("LOGIN", "hien01", PW, code=100)
    c.call("BOOK", "ECONOMY", code=302)
    book(c, "FIRST", 1, [pax()], code=200)
    book(c, "ECONOMY", 99999, [pax()], code=210)
    book(c, "ECONOMY", 902, [pax()], code=211)
    book(c, "ECONOMY", 907, [pax(seat="10A")], code=220)
    book(c, "ECONOMY", 907, [pax(), pax(), pax()], code=221)
    book(c, "ECONOMY", 1, [pax()])
    book(c, "ECONOMY", 1, [pax()])
    book(c, "ECONOMY", 1, [pax()], code=222)


# ---------------------------------------------------------------- cơ bản
@group("basic")
def test_booking_response(ctx):
    """BOOK trả 101 với n, mã đặt chỗ 6 ký tự, order id tăng dần từ 1, tổng tiền, hạn giữ = giờ + hold_seconds; mỗi ROW: thứ tự, OUT, flight id, ghế, giá"""
    cat = catalog(ctx)
    c = user(ctx, "hien01")
    t0 = time.time()
    head, rows = book(c, "ECONOMY", 1, [pax(), pax(), pax()])
    f = cat.by_id[1]
    if head[0] != "3" or not CODE.fullmatch(head[1]) or head[2] != "1" or head[3] != str(3 * f.econ_price) or abs(int(head[4]) - (t0 + HOLD)) > 2:
        raise Fail(WA, f"đầu phản hồi {head!r}")
    for k, r in enumerate(rows, 1):
        if r[0] != str(k) or r[1] != "OUT" or r[2] != "1" or r[4] != str(f.econ_price):
            raise Fail(WA, f"ROW thứ {k} là {r!r}")
    d = user(ctx, "hien02")
    head2, _ = book(d, "BUSINESS", 2, [pax()])
    if head2[2] != "2" or head2[1] == head[1]:
        raise Fail(WA, "order id phải tăng dần (2) và mã đặt chỗ khác nhau")


@group("basic")
def test_auto_seat_assignment(ctx):
    """Ghế để trống thì server chọn ghế trống đầu tiên; ghế chỉ định được xử lý trước; ghế đã có người trong dữ liệu bị bỏ qua"""
    c = user(ctx, "hien01")
    head, rows = book(c, "ECONOMY", 907, [pax(), pax()])
    if seats_of(rows) != ["10E", "10F"]:
        raise Fail(WA, f"907 chỉ còn 10E, 10F nhưng nhận {seats_of(rows)}")
    d = user(ctx, "hien02")
    head, rows = book(d, "BUSINESS", 1, [pax(seat="1D"), pax(), pax(), pax()])
    cat = catalog(ctx)
    free = [s for s in cat.by_id[1].seats(True) if s not in cat.by_id[1].taken]
    want = ["1D"] + [s for s in free if s != "1D"][:3]
    if seats_of(rows) != want:
        raise Fail(WA, f"ghế nhận {seats_of(rows)}, mong đợi {want}")


@group("basic")
def test_held_seats_disappear_from_search_and_seatmap(ctx):
    """Ghế đang giữ không còn trống trong SEARCH (số ghế trống) và SEATMAP (TAKEN); hết hạn thì trở lại"""
    cat = catalog(ctx)
    c = user(ctx, "hien01")
    other = hello(ctx, "khach")
    book(c, "ECONOMY", 907, [pax(seat="10F")])
    code, rows = cat.seatmap("907", "ECONOMY", {907: {"10F"}})
    id = other.send("SEATMAP", "907", "ECONOMY")
    head = other.expect_any(id, 101)
    got = other.expect_rows(id, int(head[0]))
    if got != rows:
        raise Fail(WA, f"SEATMAP sau khi giữ 10F: {got[:6]!r}, mong đợi {rows[:6]!r}")
    want = cat.search("HAN", "SGN", date(1), "", "1", "ECONOMY", "DEPART", "", {907: {"10F"}})
    id = other.send("SEARCH", "HAN", "SGN", date(1), "", "1", "ECONOMY", "DEPART", "")
    head = other.expect_any(id, 101)
    if other.expect_rows(id, int(head[0])) != want:
        raise Fail(WA, "SEARCH sau khi giữ ghế phải trừ ghế đang giữ khỏi số ghế trống")
    time.sleep(HOLD + 0.6)
    code, rows = cat.seatmap("907", "ECONOMY")
    id = other.send("SEATMAP", "907", "ECONOMY")
    head = other.expect_any(id, 101)
    if other.expect_rows(id, int(head[0])) != rows:
        raise Fail(WA, "đơn đã hết hạn nhưng SEATMAP vẫn còn ghế TAKEN")


@group("basic")
def test_order_query(ctx):
    """ORDER trả RES|id|100|OK|<order id>|BOOKING|<trạng thái>|<số tiền>|<hạn giữ>|<mã đặt chỗ>; đơn của người khác hoặc không có nhận 223"""
    a, b = user(ctx, "hien01"), user(ctx, "hien02")
    head, _ = book(a, "ECONOMY", 1, [pax(), pax()])
    f = a.call("ORDER", "1", want=["1", "BOOKING", "HOLD", head[3], head[4], head[1]])
    b.call("ORDER", "1", code=223)
    a.call("ORDER", "2", code=223)
    a.call("ORDER", "0", code=223)
    a.call("ORDER", "99999", code=223)
    for bad in ("abc", "", "-1", "1x"):
        a.call("ORDER", bad, code=200)
    a.call("ORDER", code=302)
    a.call("ORDER", "1", "x", code=302)


@group("basic")
def test_state_codes(ctx):
    """BOOK và ORDER: chưa HELLO 304, chưa đăng nhập 305"""
    c = connect(ctx)
    c.call("ORDER", "1", code=304)
    c.call("HELLO", "1", "judge", want=["1.0", near_now, "2"])
    c.call("ORDER", "1", code=305)
    book(c, "ECONOMY", 1, [pax()], code=305)


# ---------------------------------------------------------------- biên
@group("edge")
def test_atomic_hold(ctx):
    """Một ghế không có sẵn thì không giữ ghế nào: 220 và các ghế còn lại vẫn trống cho người khác"""
    cat = catalog(ctx)
    a, b = user(ctx, "hien01"), user(ctx, "hien02")
    book(a, "ECONOMY", 907, [pax(seat="10E"), pax(seat="10A")], code=220)       # 10A đã có người
    book(a, "ECONOMY", 907, [pax(seat="10E"), pax(seat="99Z")], code=220)       # ghế không có trong hạng
    head, rows = book(b, "ECONOMY", 907, [pax(seat="10E"), pax(seat="10F")])
    if seats_of(rows) != ["10E", "10F"]:
        raise Fail(WA, "10E phải còn trống sau lần đặt thất bại")
    book(a, "ECONOMY", 907, [pax(seat="10E")], code=220)                         # b đang giữ
    a.call("ORDER", "1", code=223)   # lần đặt thất bại không tạo đơn
    c = user(ctx, "hien03")
    head, rows = book(c, "ECONOMY", 1, [pax()])
    if head[2] != "2":
        raise Fail(WA, f"đơn thất bại không được tiêu tốn order id: đơn kế tiếp có id {head[2]}, mong đợi 2")


@group("edge")
def test_not_enough_seats(ctx):
    """Không đủ ghế trống cho số khách: 221 và không giữ gì"""
    a = user(ctx, "hien01")
    book(a, "ECONOMY", 907, [pax(), pax(), pax()], code=221)
    book(a, "ECONOMY", 907, [pax(seat="10E"), pax(), pax()], code=221)
    book(a, "ECONOMY", 906, [pax()], code=221)
    book(a, "ECONOMY", 908, [pax()], code=221)
    head, rows = book(a, "ECONOMY", 907, [pax(), pax()])
    book(user(ctx, "hien02"), "ECONOMY", 907, [pax()], code=221)


@group("edge")
def test_flight_checks(ctx):
    """Chuyến không có 210; đã hủy, đã đổi lịch, đã bay, còn dưới 3 giờ nhận 211; DELAYED và đúng 3 giờ thì đặt được"""
    c = user(ctx, "hien01")
    book(c, "ECONOMY", 0, [pax()], code=210)
    book(c, "ECONOMY", 123456, [pax()], code=210)
    for fid in (903, 905, 902, 912):
        book(c, "ECONOMY", fid, [pax()], code=211)
    book(c, "ECONOMY", 904, [pax()])
    d = user(ctx, "hien02")
    book(d, "ECONOMY", 901, [pax()])


@group("edge")
def test_too_many_pending(ctx):
    """Tối đa 2 đơn chờ thanh toán: đơn thứ 3 nhận 222; hết hạn thì đặt lại được; người khác không bị ảnh hưởng"""
    a, b = user(ctx, "hien01"), user(ctx, "hien02")
    book(a, "ECONOMY", 1, [pax()])
    book(a, "ECONOMY", 2, [pax()])
    book(a, "ECONOMY", 3, [pax()], code=222)
    book(b, "ECONOMY", 3, [pax()])
    expect_expired_push(a, 1)
    expect_expired_push(a, 2)
    book(a, "ECONOMY", 3, [pax()])
    book(a, "ECONOMY", 4, [pax()])
    book(a, "ECONOMY", 5, [pax()], code=222)


@group("edge")
def test_validation_order(ctx):
    """Thứ tự lỗi: giá trị (200) → chuyến (210, 211) → quá 2 đơn (222) → ghế (220, 221)"""
    a = user(ctx, "hien01")
    book(a, "ECONOMY", 1, [pax()])
    book(a, "ECONOMY", 2, [pax()])
    book(a, "ECONOMY", 3, [pax(seat="10A")], code=222)
    book(a, "ECONOMY", 903, [pax()], code=211)
    book(a, "ECONOMY", 99999, [pax()], code=210)
    book(a, "FIRST", 99999, [pax()], code=200)
    b = user(ctx, "hien02")
    book(b, "ECONOMY", 907, [pax(seat="10A"), pax(), pax()], code=220)


@group("edge")
def test_value_rules(ctx):
    """Giá trị sai nhận 200: hạng, email, flight id, chuyến về (chưa hỗ trợ), số khách, tên rỗng, ngày sinh, số giấy tờ, ghế sai khuôn hoặc trùng nhau"""
    c = user(ctx, "hien01")
    book(c, "economy", 1, [pax()], code=200)
    book(c, "ECONOMY", 1, [pax()], email="khong-hop-le", code=200)
    book(c, "ECONOMY", "abc", [pax()], code=200)
    book(c, "ECONOMY", "", [pax()], code=200)
    book(c, "ECONOMY", 1, [pax()], ret="2", code=200)
    book(c, "ECONOMY", 1, [pax(name="")], code=200)
    book(c, "ECONOMY", 1, [pax(name="x" * 151)], code=200)
    book(c, "ECONOMY", 1, [pax(dob="2026-13-40")], code=200)
    book(c, "ECONOMY", 1, [pax(dob="15/03/2004")], code=200)
    book(c, "ECONOMY", 1, [pax(doc="123")], code=200)
    book(c, "ECONOMY", 1, [pax(doc="12 3456789")], code=200)
    book(c, "ECONOMY", 1, [pax(seat="a1")], code=200)
    book(c, "ECONOMY", 1, [pax(seat="10")], code=200)
    book(c, "ECONOMY", 1, [pax(seat="10A"), pax(seat="10A")], code=200)
    id = c.send("BOOK", "ECONOMY", "a@example.com", "1", "", "0")
    c.expect_any(id, 200)
    id = c.send("BOOK", "ECONOMY", "a@example.com", "1", "", "10", *["x"] * 50)
    c.expect_any(id, 200)
    book(c, "ECONOMY", 1, [pax(name="Nguyễn Văn An", dob="2004-03-15", doc="001204000123")])


@group("edge")
def test_field_count_matches_passengers(ctx):
    """Tổng số trường phải đúng 7 + 5 × n; sai nhận 302 (kiểm tra sau trạng thái)"""
    c = user(ctx, "hien01")
    c.call("BOOK", "ECONOMY", "a@example.com", "1", "", "2", *["x"] * 9, code=302)
    c.call("BOOK", "ECONOMY", "a@example.com", "1", "", "1", *["x"] * 6, code=302)
    c.call("BOOK", "ECONOMY", "a@example.com", "1", "", code=302)
    c.call("BOOK", "ECONOMY", code=302)
    c.call("BOOK", code=302)
    book(c, "ECONOMY", 1, [pax() for _ in range(9)])


@group("edge")
def test_nine_passengers(ctx):
    """9 hành khách (52 trường) đặt được; hàng ghế không bị lẫn lộn"""
    c = user(ctx, "hien01")
    head, rows = book(c, "ECONOMY", 909, [pax() for _ in range(9)])
    if head[0] != "9" or seats_of(rows) != [seat_name(False, k) for k in range(3, 12)]:
        raise Fail(WA, f"909 có 10A, 10B đã có người; 9 ghế đầu tiên còn trống là 10C...: {seats_of(rows)}")


@group("edge")
def test_booking_survives_disconnect(ctx):
    """Client ngắt kết nối thì đơn vẫn giữ ghế tới khi hết hạn; đăng nhập lại thấy đơn HOLD"""
    a = user(ctx, "hien01")
    book(a, "ECONOMY", 907, [pax(seat="10E")])
    a.close()
    time.sleep(0.2)
    b = user(ctx, "hien02")
    book(b, "ECONOMY", 907, [pax(seat="10E")], code=220)
    a2 = hello(ctx, "hien01-lai")
    a2.call("LOGIN", "hien01", PW, code=100)
    a2.call("ORDER", "1", want=["1", "BOOKING", "HOLD", INT, INT, CODE])
    time.sleep(HOLD + 0.6)
    book(b, "ECONOMY", 907, [pax(seat="10E")])


# ---------------------------------------------------------------- hết hạn và tin đẩy
@group("edge")
@timeout(15)
def test_expiry_pushes_to_owner_online(ctx):
    """Hết hạn: chủ đơn đang online nhận PUSH|ORDER|<order id>|EXPIRED|<notification id>|<nội dung> trong vòng 1 giây; ORDER báo EXPIRED; ghế trở lại"""
    a, b = user(ctx, "hien01"), user(ctx, "hien02")
    align()
    t0 = time.time()
    book(a, "ECONOMY", 907, [pax(seat="10E")])
    book(b, "ECONOMY", 1, [pax()])
    f = a.expect_push("ORDER", "1", "EXPIRED", INT, REST, timeout=HOLD + 2)
    waited = time.time() - t0
    if waited < HOLD - 0.4 or waited > HOLD + 0.6:
        raise Fail(WA, f"PUSH tới sau {waited:.2f} giây, mong đợi khoảng {HOLD} giây (hết hạn giữ ghế) cộng tối đa nửa giây trễ")
    nid_a = int(f[2])
    nid_b = expect_expired_push(b, 2)
    if sorted([nid_a, nid_b]) != [1, 2]:
        raise Fail(WA, f"notification id phải là 1 và 2 (tăng dần theo thứ tự tạo), nhận {nid_a} và {nid_b}")
    a.call("ORDER", "1", want=["1", "BOOKING", "EXPIRED", INT, INT, CODE])
    book(b, "ECONOMY", 907, [pax(seat="10E")])
    a.expect_silence(0.3)


@group("edge")
@timeout(15)
def test_expiry_while_owner_offline(ctx):
    """Chủ đơn không còn kết nối khi đơn hết hạn: server không chết, không gửi nhầm cho ai; đăng nhập lại thấy EXPIRED"""
    a = user(ctx, "hien01")
    book(a, "ECONOMY", 907, [pax(seat="10E")])
    bystander = user(ctx, "hien02")
    a.c.reset()
    time.sleep(HOLD + 1.0)
    ctx.expect_alive()
    bystander.expect_silence(0.3)
    a2 = hello(ctx, "again")
    a2.call("LOGIN", "hien01", PW, code=100)
    a2.call("ORDER", "1", want=["1", "BOOKING", "EXPIRED", INT, INT, CODE])
    a2.expect_silence(0.3)


@group("edge")
@args("{port}", "32", "1", "server.log", "1797355800")
@timeout(25)
def test_expired_is_visible_immediately(ctx):
    """Ngay sau hạn giữ (chưa kịp để luồng nền quét), BOOK / ORDER / SEARCH / SEATMAP đã thấy đơn EXPIRED và ghế trống lại; mỗi lệnh thử 2 lần"""
    cat = catalog(ctx)
    a, b = user(ctx, "hien01"), user(ctx, "hien02")
    for rnd in range(8):
        op = ("BOOK", "ORDER", "SEARCH", "SEATMAP")[rnd % 4]
        got_push = False
        align()
        head, _ = book(a, "ECONOMY", 907, [pax(seat="10E")])
        # chờ tới ngay sau hạn (tính theo giây nguyên): luồng nền (quét mỗi 100 ms) hầu như chưa kịp chạy
        time.sleep(max(0.0, int(head[4]) + 0.02 - time.time()))
        if op == "BOOK":
            book(b, "ECONOMY", 907, [pax(seat="10E")])
            time.sleep(1.2)   # đơn của b cũng hết hạn trước vòng sau
            b.expect_push("ORDER", INT, "EXPIRED", INT, REST, timeout=2)
        elif op == "ORDER":
            id = a.send("ORDER", head[2])
            f = a.read(2.0)
            if f[0] == "PUSH":   # luồng nền có thể đẩy tin trước khi phản hồi tới: hợp lệ
                got_push = True
                f = a.read(2.0)
            if f[:3] != ["RES", id, "100"] or f[6] != "EXPIRED":
                raise Fail(WA, f"ORDER ngay sau hạn: nhận {f!r}, mong đợi trạng thái EXPIRED")
        elif op == "SEARCH":
            want = cat.search("HAN", "SGN", date(1), "", "1", "ECONOMY", "DEPART", "")
            id = b.send("SEARCH", "HAN", "SGN", date(1), "", "1", "ECONOMY", "DEPART", "")
            h = b.expect_any(id, 101)
            if b.expect_rows(id, int(h[0])) != want:
                raise Fail(WA, "SEARCH ngay sau khi đơn hết hạn vẫn trừ ghế của đơn đã hết hạn")
        else:
            code, want = cat.seatmap("907", "ECONOMY")
            id = b.send("SEATMAP", "907", "ECONOMY")
            h = b.expect_any(id, 101)
            if b.expect_rows(id, int(h[0])) != want:
                raise Fail(WA, "SEATMAP ngay sau khi đơn hết hạn vẫn báo ghế TAKEN")
        if not got_push:
            a.expect_push("ORDER", head[2], "EXPIRED", INT, REST, timeout=2)


@group("edge")
@args("{port}", "32", "1", "server.log", "1797355800")
@timeout(15)
def test_hold_seconds_from_argument(ctx):
    """hold_seconds = 1: đơn hết hạn sau khoảng 1 giây và hạn giữ trong phản hồi cách giờ hiện tại 1 giây"""
    c = user(ctx, "hien01")
    align()
    t0 = time.time()
    head, _ = book(c, "ECONOMY", 1, [pax()])
    if abs(int(head[4]) - (t0 + 1)) > 1.5:
        raise Fail(WA, f"hạn giữ {head[4]} không cách giờ hiện tại 1 giây")
    c.expect_push("ORDER", "1", "EXPIRED", INT, REST, timeout=3)
    if time.time() - t0 > 1.6:
        raise Fail(WA, "PUSH tới quá muộn so với hold_seconds = 1")


# ---------------------------------------------------------------- đồng thời
@group("concurrency")
@timeout(20)
def test_ten_clients_one_seat(ctx):
    """10 client cùng lúc giữ cùng một ghế: đúng một người được, chín người nhận 220"""
    cs = [user(ctx, f"user{i:02d}") for i in range(10)]
    results = []
    barrier = threading.Barrier(10)

    def go(c):
        barrier.wait()
        c.send("BOOK", "ECONOMY", "a@example.com", "909", "", "1", "Nguyen", "", "", "11A", "")
        f = c.read(5.0)
        results.append(int(f[2]))
        if f[2] == "101":
            c.expect_rows(f[1], int(f[4]))

    ts = [threading.Thread(target=go, args=(c,)) for c in cs]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    if sorted(results) != [101] + [220] * 9:
        raise Fail(WA, f"kết quả {sorted(results)}, mong đợi một 101 và chín 220")


@group("concurrency")
@timeout(25)
def test_no_double_booking(ctx):
    """20 client cùng đặt 3 ghế tự chọn trên cùng một chuyến 20 lần: không ghế nào bị giữ hai lần, số ghế giữ đúng bằng số ghế trống"""
    cat = catalog(ctx)
    f = cat.by_id[909]
    free_before = len(f.seats(False)) - len(f.taken)
    cs = [user(ctx, f"user{i:02d}") for i in range(20)]
    got = []
    lock = threading.Lock()
    barrier = threading.Barrier(20)

    def go(c):
        barrier.wait()
        for _ in range(2):
            c.send("BOOK", "ECONOMY", "a@example.com", "909", "", "3", *(["Nguyen", "", "", "", ""] * 3))
            r = c.read(5.0)
            if r[2] == "101":
                rows = c.expect_rows(r[1], int(r[4]))
                with lock:
                    got.extend(seats_of(rows))
            elif r[2] not in ("222", "221"):
                raise Fail(WA, f"mã lạ {r[2]}")

    ts = [threading.Thread(target=go, args=(c,)) for c in cs]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    if len(got) != len(set(got)):
        dup = sorted({s for s in got if got.count(s) > 1})
        raise Fail(WA, f"ghế bị giữ hai lần: {dup}")
    if len(got) != min(20 * 2 * 3, free_before) and len(got) != 20 * 2 * 3:
        raise Fail(WA, f"giữ {len(got)} ghế")


@group("concurrency")
@timeout(25)
def test_push_never_inside_multiline_response(ctx):
    """Tin PUSH không chen vào giữa RES 101 và các dòng ROW của cùng một phản hồi (gửi cả khối trong một lần)"""
    cat = catalog(ctx)
    a = user(ctx, "hien01")
    helper = user(ctx, "hien02")
    # 12 đơn hết hạn rải rác trong lúc a tải sơ đồ ghế liên tục
    pending = 0
    stop = time.time() + HOLD * 4 + 2.5
    pushes = 0
    sent = 0
    next_book = 0
    in_flight = []
    while time.time() < stop and pushes < 6:
        if time.time() >= next_book and sent < 6:
            id = a.send("BOOK", "ECONOMY", "a@example.com", str(1 + sent), "", "1", "Nguyen", "", "", "", "")
            in_flight.append(("book", id))
            sent += 1
            next_book = time.time() + 0.9
        id = a.send("SEATMAP", "909", "ECONOMY")
        in_flight.append(("map", id))
        while in_flight:
            kind, id = in_flight[0]
            f = a.read(5.0)
            if f[0] == "PUSH":
                pushes += 1
                continue
            if f[0] != "RES" or f[1] != id:
                raise Fail(WA, f"thứ tự phản hồi sai: mong đợi RES|{id}, nhận {f[:3]!r}")
            in_flight.pop(0)
            if f[2] == "101":
                n = int(f[4])
                for k in range(n):
                    row = a.read(5.0)
                    if row[0] != "ROW" or row[1] != id:
                        raise Fail(WA, f"dòng thứ {k + 1}/{n} của phản hồi {id} là {row[:3]!r}: tin khác chen vào giữa phản hồi nhiều dòng")
    if pushes < 4:
        raise Fail(WA, f"chỉ nhận {pushes} tin PUSH, bộ chấm cần ít nhất 4 để kiểm tra")


@group("robust")
@timeout(25)
def test_many_orders_expire_together(ctx):
    """30 người cùng đặt, cùng hết hạn: mỗi người nhận đúng một PUSH với notification id khác nhau; server sống"""
    cs = [user(ctx, f"user{i:02d}") for i in range(30)]
    align()
    t0 = time.time()
    for k, c in enumerate(cs):
        book(c, "ECONOMY", 1 + (k % 20), [pax()])
    nids = []
    for k, c in enumerate(cs):
        nids.append(expect_expired_push(c, k + 1, timeout=HOLD + 3))
    if time.time() - t0 > HOLD + 0.8:
        raise Fail(WA, f"30 tin PUSH tới sau {time.time() - t0:.2f} giây, quá muộn so với hold_seconds = {HOLD}")
    if sorted(nids) != list(range(1, 31)):
        raise Fail(WA, f"notification id nhận được {sorted(nids)}, mong đợi 1..30 mỗi số một lần")
    for c in cs:
        c.expect_silence(0.05)


# ---------------------------------------------------------------- mô hình ngẫu nhiên
@group("robust")
@args("{port}", "32", "900", "server.log", "1797355800")
@timeout(25)
def test_random_bookings_vs_model(ctx):
    """500 thao tác ngẫu nhiên (BOOK nhiều kiểu, ORDER, SEATMAP, SEARCH) của 4 người trên vài chuyến, so với mô hình (hold 900 giây: không hết hạn)"""
    rng = ctx.rng
    cat = catalog(ctx)
    users = [user(ctx, f"user{i:02d}") for i in range(4)]
    held = {}                 # flight id -> set(seat) (ghế đang giữ, mọi hạng; tên ghế hai hạng không trùng)
    orders = []               # (chủ, order id)
    pending = [0] * 4
    next_order = 1
    fids = [907, 906, 908, 1, 2, 909, 904, 901, 902, 903, 99999]
    for _ in range(500):
        i = rng.randrange(4)
        c = users[i]
        op = rng.choice(["book", "book", "book", "order", "map", "search"])
        if op == "book":
            fid = rng.choice(fids)
            cls = rng.choice(["ECONOMY", "ECONOMY", "BUSINESS"])
            n = rng.choice([1, 1, 2, 3])
            seats = [rng.choice(["", "", "10E", "10F", "10A", "11B", "1A", "1C"]) for _ in range(n)]
            f = cat.by_id.get(fid)
            business = cls == "BUSINESS"
            dup = len({s for s in seats if s}) != len([s for s in seats if s])
            if dup:
                book(c, cls, fid, [pax(seat=s) for s in seats], code=200)
                continue
            if f is None:
                book(c, cls, fid, [pax(seat=s) for s in seats], code=210)
                continue
            if f.status not in ("SCHEDULED", "DELAYED") or f.depart < NOW + 3 * HOUR:
                book(c, cls, fid, [pax(seat=s) for s in seats], code=211)
                continue
            if pending[i] >= 2:
                book(c, cls, fid, [pax(seat=s) for s in seats], code=222)
                continue
            gone = held.get(fid, set())
            names = f.seats(business)
            avail = [s for s in names if s not in f.taken and s not in gone]
            if any(s and s not in avail for s in seats):
                book(c, cls, fid, [pax(seat=s) for s in seats], code=220)
                continue
            fixed = {s for s in seats if s}
            rest = [s for s in avail if s not in fixed]
            need = sum(1 for s in seats if not s)
            if need > len(rest):
                book(c, cls, fid, [pax(seat=s) for s in seats], code=221)
                continue
            pick = iter(rest)
            want = [s if s else next(pick) for s in seats]
            head, rows = book(c, cls, fid, [pax(seat=s) for s in seats])
            if seats_of(rows) != want or head[2] != str(next_order) or head[3] != str(n * f.price(business)):
                raise Fail(WA, f"BOOK {cls} {fid} {seats}: nhận ghế {seats_of(rows)}, order {head[2]}, tổng {head[3]}; mong đợi {want}, order {next_order}")
            held.setdefault(fid, set()).update(want)
            orders.append((i, next_order, head))
            pending[i] += 1
            next_order += 1
        elif op == "order" and orders:
            owner, oid, head = rng.choice(orders)
            if owner == i:
                c.call("ORDER", str(oid), want=[str(oid), "BOOKING", "HOLD", head[3], head[4], head[1]])
            else:
                c.call("ORDER", str(oid), code=223)
        elif op == "map":
            fid = rng.choice(["907", "906", "1", "909", "2"])
            cls = rng.choice(["ECONOMY", "BUSINESS"])
            code, want = cat.seatmap(fid, cls, {int(k): v for k, v in held.items()})
            id = c.send("SEATMAP", fid, cls)
            head = c.expect_any(id, 101)
            if c.expect_rows(id, int(head[0])) != want:
                raise Fail(WA, f"SEATMAP {fid} {cls} khác mô hình sau các lần giữ ghế")
        else:
            d = date(rng.choice([0, 1, 2]))
            cls = rng.choice(["ECONOMY", "BUSINESS"])
            want = cat.search("HAN", "SGN", d, "", str(rng.choice([1, 2])), cls, "DEPART", "", {int(k): v for k, v in held.items()})
            n = "1"
            want = cat.search("HAN", "SGN", d, "", n, cls, "DEPART", "", {int(k): v for k, v in held.items()})
            id = c.send("SEARCH", "HAN", "SGN", d, "", n, cls, "DEPART", "")
            head = c.expect_any(id, 101)
            if c.expect_rows(id, int(head[0])) != want:
                raise Fail(WA, "SEARCH sau các lần giữ ghế khác mô hình")
