# Thư viện: judge/runner/suite_proj.py, suite_flights.py. Server: ./server <cổng> 32 900 server.log 1797355800 (đồng hồ chuyến bay cố định)
import re
import threading
import time

from njlib import WA, Fail, group, sample, timeout
from suite_flights import NOW, Catalog, MAX_ROWS, parse_date, vn_day
from suite_proj import INT, REST, connect, hello, near_now

D0 = vn_day(NOW)


def date(offset):
    import datetime
    return (datetime.date(1970, 1, 1) + datetime.timedelta(days=D0 + offset)).isoformat()


def catalog(ctx):
    return Catalog(ctx.read_file("flights.txt"))


def show(rows, k=3):
    return [("|".join(r))[:90] for r in rows[:k]]


def check_search(c, cat, frm, to, d, ret="", n="1", cls="ECONOMY", sort="", airline="", note=""):
    """Gửi SEARCH rồi so với mô hình (hoặc mong đợi 200)."""
    want = cat.search(frm, to, d, ret, n, cls, sort, airline)
    id = c.send("SEARCH", frm, to, d, ret, n, cls, sort, airline)
    if want is None:
        c.expect_any(id, 200)
        return None
    head = c.expect_any(id, 101)
    if head != [str(len(want))]:
        raise Fail(WA, f"{note}SEARCH {frm}-{to} {d} {ret} n={n} {cls} {sort} {airline}: số dòng {head!r}, mong đợi {len(want)}")
    rows = c.expect_rows(id, len(want))
    if rows != want:
        i = next((k for k in range(len(want)) if rows[k] != want[k]), 0)
        raise Fail(WA, f"{note}SEARCH {frm}-{to} {d} n={n} {cls} {sort} {airline}: dòng {i + 1} là {'|'.join(rows[i])!r}, mong đợi {'|'.join(want[i])!r}")
    return rows


def check_compare(c, cat, frm, to, d, n="1", cls="ECONOMY"):
    want = cat.compare(frm, to, d, n, cls)
    id = c.send("COMPARE", frm, to, d, n, cls)
    if want is None:
        c.expect_any(id, 200)
        return
    head = c.expect_any(id, 101)
    if head != [str(len(want))]:
        raise Fail(WA, f"COMPARE {frm}-{to} {d} n={n} {cls}: n = {head!r}, mong đợi {len(want)}")
    rows = c.expect_rows(id, len(want))
    if rows != want:
        raise Fail(WA, f"COMPARE {frm}-{to} {d} n={n} {cls}: nhận {show(rows)!r}, mong đợi {show(want)!r}")


def check_seatmap(c, cat, fid, cls):
    code, want = cat.seatmap(fid, cls)
    id = c.send("SEATMAP", fid, cls)
    if code != 100:
        c.expect_any(id, code)
        return
    head = c.expect_any(id, 101)
    if head != [str(len(want))]:
        raise Fail(WA, f"SEATMAP {fid} {cls}: n = {head!r}, mong đợi {len(want)}")
    rows = c.expect_rows(id, len(want))
    if rows != want:
        raise Fail(WA, f"SEATMAP {fid} {cls}: nhận {show(rows)!r}, mong đợi {show(want)!r}")


def ids(rows):
    return [int(r[1]) for r in rows]


# ---------------------------------------------------------------- mẫu
@sample
def test_example_search(ctx):
    """Ví dụ trong đề: tìm HAN-SGN hôm nay, một khách phổ thông, sắp theo giá"""
    cat = catalog(ctx)
    c = hello(ctx)
    rows = check_search(c, cat, "HAN", "SGN", date(0), "", "1", "ECONOMY", "PRICE")
    if not rows:
        raise Fail(WA, "dữ liệu mẫu phải có chuyến HAN-SGN hôm nay")


@sample
def test_example_errors(ctx):
    """Mỗi mã lỗi: 200 (giá trị), 210 (không có chuyến), 304 (chưa HELLO), 302 (sai số trường)"""
    c = connect(ctx)
    c.call("SEARCH", "HAN", "SGN", date(1), "", "1", "ECONOMY", "", "", code=304)
    c.call("HELLO", "1", "judge", want=["1.0", near_now, "900"])
    c.call("SEARCH", "HAN", "HAN", date(1), "", "1", "ECONOMY", "", "", code=200)
    c.call("SEATMAP", "99999", "ECONOMY", code=210)
    c.call("SEARCH", "HAN", "SGN", code=302)


# ---------------------------------------------------------------- cơ bản
@group("basic")
def test_search_row_format(ctx):
    """Mỗi ROW đủ 14 trường: OUT, flight id, hãng, tên hãng, số hiệu, từ, đến, giờ đi, giờ đến, số phút, hạng, giá, ghế trống, trạng thái"""
    cat = catalog(ctx)
    c = hello(ctx)
    rows = check_search(c, cat, "HAN", "SGN", date(2), "", "2", "ECONOMY", "PRICE")
    r = rows[0]
    if len(r) != 14 or r[0] != "OUT" or int(r[8]) != int(r[7]) + int(r[9]) * 60:
        raise Fail(WA, f"dòng đầu {r!r}")


@group("basic")
def test_search_sorts(ctx):
    """Sắp xếp PRICE (mặc định), DURATION, DEPART; cùng khóa thì theo giờ đi rồi flight id"""
    cat = catalog(ctx)
    c = hello(ctx)
    for sort in ("", "PRICE", "DURATION", "DEPART"):
        for day in (1, 2, 3):
            check_search(c, cat, "HAN", "SGN", date(day), "", "1", "ECONOMY", sort)
    rows = check_search(c, cat, "HAN", "SGN", date(2), "", "1", "ECONOMY", "PRICE")
    pos = {int(r[1]): k for k, r in enumerate(rows)}
    if pos[913] > pos[914]:
        raise Fail(WA, "chuyến 913 và 914 cùng giá, cùng giờ: phải xếp theo flight id (913 trước 914)")


@group("basic")
def test_search_airline_filter(ctx):
    """Lọc theo hãng; hãng không có chuyến cho n = 0"""
    cat = catalog(ctx)
    c = hello(ctx)
    for airline in ("VN", "VJ", "VU", "QH", ""):
        check_search(c, cat, "HAN", "SGN", date(1), "", "1", "ECONOMY", "", airline)


@group("basic")
def test_search_round_trip(ctx):
    """Khứ hồi: các dòng OUT rồi các dòng RET (mỗi nhóm sắp riêng); n là tổng số dòng"""
    cat = catalog(ctx)
    c = hello(ctx)
    rows = check_search(c, cat, "HAN", "SGN", date(0), date(3), "1", "ECONOMY", "PRICE")
    dirs = [r[0] for r in rows]
    if "RET" not in dirs or dirs != sorted(dirs, key=lambda x: x != "OUT"):
        raise Fail(WA, "các dòng OUT phải đứng trước các dòng RET và phải có dòng RET")
    check_search(c, cat, "HAN", "SGN", date(2), date(2), "2", "ECONOMY", "DEPART")
    check_search(c, cat, "SGN", "HAN", date(2), date(3), "1", "BUSINESS", "DURATION")


@group("basic")
def test_search_business(ctx):
    """Hạng BUSINESS dùng giá và số ghế của hạng thương gia"""
    cat = catalog(ctx)
    c = hello(ctx)
    for day in (0, 1, 2):
        check_search(c, cat, "HAN", "SGN", date(day), "", "1", "BUSINESS", "PRICE")
        check_search(c, cat, "HAN", "DAD", date(day), "", "3", "BUSINESS", "DEPART")


@group("basic")
def test_compare(ctx):
    """COMPARE: mỗi hãng có chuyến phù hợp một dòng (mã hãng tăng dần): số chuyến, giá thấp nhất, giá trung bình làm tròn xuống, số phút ngắn nhất, giờ đi sớm nhất"""
    cat = catalog(ctx)
    c = hello(ctx)
    for day in (0, 1, 2, 3):
        check_compare(c, cat, "HAN", "SGN", date(day))
        check_compare(c, cat, "SGN", "HAN", date(day), "2", "BUSINESS")
    check_compare(c, cat, "HAN", "DAD", date(1), "9", "ECONOMY")


@group("basic")
def test_seatmap(ctx):
    """SEATMAP: mọi ghế của hạng đã chọn theo thứ tự, FREE hoặc TAKEN"""
    cat = catalog(ctx)
    c = hello(ctx)
    for fid in ("1", "2", "3", "50", "100", "907", "906", "908"):
        for cls in ("ECONOMY", "BUSINESS"):
            check_seatmap(c, cat, fid, cls)


@group("basic")
def test_allowed_states(ctx):
    """SEARCH, COMPARE, SEATMAP dùng được ở READY và AUTHENTICATED; chưa HELLO nhận 304"""
    cat = catalog(ctx)
    c = connect(ctx)
    c.call("COMPARE", "HAN", "SGN", date(1), "1", "ECONOMY", code=304)
    c.call("SEATMAP", "1", "ECONOMY", code=304)
    c.call("HELLO", "1", "judge", want=["1.0", near_now, "900"])
    check_search(c, cat, "HAN", "SGN", date(1))
    c.call("REGISTER", "hien01", "h@example.com", "matkhau123", "", want=["2"])
    c.call("LOGIN", "hien01", "matkhau123", want=["2", "hien01", "0", re.compile(r"[0-9a-f]{32}")])
    check_search(c, cat, "HAN", "SGN", date(1))
    check_compare(c, cat, "HAN", "SGN", date(1))
    check_seatmap(c, cat, "1", "ECONOMY")


# ---------------------------------------------------------------- biên
@group("edge")
def test_three_hour_boundary(ctx):
    """Chuyến còn đúng 3 giờ nữa (901) được bán; còn thiếu 1 giây (902) thì không"""
    cat = catalog(ctx)
    c = hello(ctx)
    rows = check_search(c, cat, "HAN", "SGN", date(0), "", "1", "ECONOMY", "DEPART")
    got = ids(rows)
    if 901 not in got or 902 in got or 912 in got:
        raise Fail(WA, f"hôm nay phải có 901, không có 902 (thiếu 1 giây) và 912 (đã bay); nhận {got}")


@group("edge")
def test_status_filter(ctx):
    """Chỉ SCHEDULED và DELAYED: chuyến CANCELLED (903) và RESCHEDULED (905) bị loại, DELAYED (904) còn"""
    cat = catalog(ctx)
    c = hello(ctx)
    got = ids(check_search(c, cat, "HAN", "SGN", date(1), "", "1", "ECONOMY", "DEPART"))
    if 903 in got or 905 in got or 904 not in got:
        raise Fail(WA, f"trạng thái: nhận {got}")


@group("edge")
def test_free_seat_filter(ctx):
    """Chỉ chuyến còn đủ ghế trống cho n khách: 906 hết ghế phổ thông, 907 còn 2 ghế, 908 không có ghế phổ thông"""
    cat = catalog(ctx)
    c = hello(ctx)
    for n in "123":
        got = ids(check_search(c, cat, "HAN", "SGN", date(1), "", n, "ECONOMY", "DEPART"))
        if 906 in got or 908 in got or (907 in got) != (int(n) <= 2):
            raise Fail(WA, f"n={n}: nhận {got}")
    got = ids(check_search(c, cat, "HAN", "SGN", date(1), "", "1", "BUSINESS", "DEPART"))
    if 908 not in got:
        raise Fail(WA, "908 có ghế thương gia nên phải xuất hiện khi tìm BUSINESS")


@group("edge")
def test_day_boundary_vietnam_time(ctx):
    """Ngày tính theo giờ Việt Nam (UTC+7): 23:59:59 thuộc ngày 1, 00:00:00 thuộc ngày 2"""
    cat = catalog(ctx)
    c = hello(ctx)
    d1 = ids(check_search(c, cat, "HAN", "DAD", date(1), "", "1", "ECONOMY", "DEPART"))
    d2 = ids(check_search(c, cat, "HAN", "DAD", date(2), "", "1", "ECONOMY", "DEPART"))
    if 910 not in d1 or 910 in d2 or 911 not in d2 or 911 in d1:
        raise Fail(WA, f"ranh giới ngày: ngày 1 {d1}, ngày 2 {d2}")


@group("edge")
def test_date_rules(ctx):
    """Ngày hôm nay hợp lệ; hôm qua, ngày không có trong lịch, sai khuôn đều 200; ngày về trước ngày đi 200; ngày về bằng ngày đi hợp lệ"""
    cat = catalog(ctx)
    c = hello(ctx)
    check_search(c, cat, "HAN", "SGN", date(0))
    for bad in (date(-1), "2026-02-30", "2026-13-01", "2026-12-32", "26-12-20", "2026/12/20", "2026-1-5", "abcd-ef-gh", "2027-02-29", "2026-12-20T", "2026-12-2 ", "2100-02-29", "2026-02-29", "2026-04-31", "2026-00-10", "2026-06-00"):
        c.call("SEARCH", "HAN", "SGN", bad, "", "1", "ECONOMY", "", "", code=200)
    c.call("SEARCH", "HAN", "SGN", date(2), date(1), "1", "ECONOMY", "", "", code=200)
    c.call("SEARCH", "HAN", "SGN", date(2), "2026-99-99", "1", "ECONOMY", "", "", code=200)
    check_search(c, cat, "HAN", "SGN", date(2), date(2))
    check_search(c, cat, "HAN", "SGN", "2028-02-29", "", "1", "ECONOMY")   # năm nhuận: hợp lệ, chỉ là không có chuyến


@group("edge")
def test_value_rules(ctx):
    """Sai giá trị nhận 200: cùng điểm đi/đến, mã sân bay sai khuôn, số khách ngoài 1–9, hạng sai, sắp xếp sai, mã hãng sai"""
    c = hello(ctx)
    d = date(1)
    bad = [("HAN", "HAN", "1", "ECONOMY", "", ""), ("han", "SGN", "1", "ECONOMY", "", ""), ("HA", "SGN", "1", "ECONOMY", "", ""),
           ("HANX", "SGN", "1", "ECONOMY", "", ""), ("", "SGN", "1", "ECONOMY", "", ""), ("H1N", "SGN", "1", "ECONOMY", "", ""),
           ("HAN", "SGN", "0", "ECONOMY", "", ""), ("HAN", "SGN", "10", "ECONOMY", "", ""), ("HAN", "SGN", "-1", "ECONOMY", "", ""),
           ("HAN", "SGN", "", "ECONOMY", "", ""), ("HAN", "SGN", "1", "economy", "", ""), ("HAN", "SGN", "1", "FIRST", "", ""),
           ("HAN", "SGN", "1", "", "", ""), ("HAN", "SGN", "1", "ECONOMY", "price", ""), ("HAN", "SGN", "1", "ECONOMY", "CHEAP", ""),
           ("HAN", "SGN", "1", "ECONOMY", "", "V"), ("HAN", "SGN", "1", "ECONOMY", "", "vn"), ("HAN", "SGN", "1", "ECONOMY", "", "VNA"),
           ("HAN", "SGN", "01", "ECONOMY", "", ""), ("HAN", "SGN", "1.0", "ECONOMY", "", "")]
    for frm, to, n, cls, sort, airline in bad:
        c.call("SEARCH", frm, to, d, "", n, cls, sort, airline, code=200)
    cat = catalog(ctx)
    for n in "123456789":
        check_search(c, cat, "HAN", "SGN", d, "", n, "ECONOMY")   # 1..9 đều hợp lệ (có thể không có chuyến nào)


@group("edge")
def test_unknown_airports_are_empty_not_error(ctx):
    """Sân bay đúng khuôn nhưng không có chuyến nào cho n = 0, không phải lỗi"""
    cat = catalog(ctx)
    c = hello(ctx)
    check_search(c, cat, "XXX", "YYY", date(1))
    check_search(c, cat, "SGN", "DAD", date(1))
    check_compare(c, cat, "XXX", "YYY", date(1))


@group("edge")
def test_field_counts(ctx):
    """SEARCH phải 10 trường, COMPARE 7, SEATMAP 4"""
    c = hello(ctx)
    d = date(1)
    c.call("SEARCH", "HAN", "SGN", d, "", "1", "ECONOMY", "", code=302)
    c.call("SEARCH", "HAN", "SGN", d, "", "1", "ECONOMY", "", "", "x", code=302)
    c.call("COMPARE", "HAN", "SGN", d, "1", code=302)
    c.call("COMPARE", "HAN", "SGN", d, "1", "ECONOMY", "x", code=302)
    c.call("SEATMAP", "1", code=302)
    c.call("SEATMAP", "1", "ECONOMY", "x", code=302)


@group("edge")
def test_seatmap_rules(ctx):
    """SEATMAP: flight id không phải số hoặc hạng sai là 200; không có chuyến là 210; chuyến 240 ghế bị cắt ở 200 dòng"""
    cat = catalog(ctx)
    c = hello(ctx)
    for bad in ("abc", "", "-1", "1x", "1.5"):
        c.call("SEATMAP", bad, "ECONOMY", code=200)
    c.call("SEATMAP", "1", "FIRST", code=200)
    c.call("SEATMAP", "1", "", code=200)
    for missing in ("0", "99999", "5000"):
        c.call("SEATMAP", missing, "ECONOMY", code=210)
    id = c.send("SEATMAP", "909", "ECONOMY")
    head = c.expect_any(id, 101)
    if head != [str(MAX_ROWS)]:
        raise Fail(WA, f"chuyến 909 có 240 ghế: tối đa 200 dòng ROW, n = {head!r}")
    rows = c.expect_rows(id, MAX_ROWS)
    if rows[0] != ["10A", "TAKEN"] or rows[1] != ["10B", "TAKEN"] or rows[2] != ["10C", "FREE"]:
        raise Fail(WA, f"ghế đầu của 909: {rows[:3]!r}")
    c.call("PING", want=[near_now])   # không dư dòng nào


@group("edge")
def test_search_row_limit_200(ctx):
    """Tuyến có 205 chuyến hợp lệ: SEARCH chỉ trả tối đa 200 dòng ROW (n = 200), theo đúng thứ tự sắp xếp"""
    cat = catalog(ctx)
    c = hello(ctx)
    for sort in ("PRICE", "DEPART"):
        rows = check_search(c, cat, "XAA", "XBB", date(3), "", "1", "ECONOMY", sort)
        if len(rows) != MAX_ROWS:
            raise Fail(WA, f"phải cắt ở {MAX_ROWS} dòng, nhận {len(rows)}")
    c.call("PING", want=[near_now])


@group("edge")
def test_empty_result_still_list(ctx):
    """Không có kết quả vẫn trả 101 với n = 0 và không có dòng ROW"""
    c = hello(ctx)
    id = c.send("SEARCH", "HAN", "SGN", date(3), "", "9", "BUSINESS", "", "QH")
    head = c.expect_any(id, 101)
    if head != ["0"]:
        raise Fail(WA, f"n = {head!r}")
    c.call("PING", want=[near_now])


# ---------------------------------------------------------------- luồng TCP
@group("stream")
def test_byte_by_byte(ctx):
    """SEARCH cắt vụn từng byte"""
    cat = catalog(ctx)
    c = hello(ctx)
    line = f"SEARCH|5|HAN|SGN|{date(2)}||1|ECONOMY|PRICE|\n"
    c.c.send_slowly(line, chunk=1, delay=0.002)
    want = cat.search("HAN", "SGN", date(2), "", "1", "ECONOMY", "PRICE", "")
    head = c.expect_any("5", 101)
    if head != [str(len(want))] or c.expect_rows("5", len(want)) != want:
        raise Fail(WA, "kết quả khác mô hình")


@group("stream")
def test_pipelined_requests(ctx):
    """30 yêu cầu (SEARCH, COMPARE, SEATMAP) gửi dồn trong một lần: phản hồi về đúng thứ tự, mỗi phản hồi liền mạch"""
    cat = catalog(ctx)
    c = hello(ctx)
    plan = []
    lines = ""
    for i in range(10):
        d = date(i % 4)
        lines += f"SEARCH|{100 + i}|HAN|SGN|{d}||1|ECONOMY|DEPART|\nCOMPARE|{200 + i}|SGN|HAN|{d}|1|ECONOMY\nSEATMAP|{300 + i}|{1 + i}|BUSINESS\n"
        plan.append(("S", 100 + i, cat.search("HAN", "SGN", d, "", "1", "ECONOMY", "DEPART", "")))
        plan.append(("C", 200 + i, cat.compare("SGN", "HAN", d, "1", "ECONOMY")))
        plan.append(("M", 300 + i, cat.seatmap(str(1 + i), "BUSINESS")[1]))
    c.raw(lines)
    for kind, id, want in plan:
        head = c.expect_any(str(id), 101)
        if head != [str(len(want))] or c.expect_rows(str(id), len(want)) != want:
            raise Fail(WA, f"phản hồi của yêu cầu {kind}{id} khác mô hình")


# ---------------------------------------------------------------- bền vững
@group("robust")
@timeout(20)
def test_random_queries_vs_model(ctx):
    """400 truy vấn ngẫu nhiên (hợp lệ lẫn không hợp lệ) so với mô hình"""
    rng = ctx.rng
    cat = catalog(ctx)
    c = hello(ctx)
    ports = ["HAN", "SGN", "DAD", "XXX", "han", "HA"]
    for _ in range(400):
        kind = rng.choice(["S", "S", "S", "C", "M"])
        d = date(rng.choice([-1, 0, 1, 2, 3, 4]))
        frm, to = rng.choice(ports), rng.choice(ports)
        n = rng.choice(["1", "1", "2", "3", "9", "0", "10"])
        cls = rng.choice(["ECONOMY", "ECONOMY", "BUSINESS", "FIRST"])
        if kind == "S":
            ret = rng.choice(["", "", date(rng.choice([0, 2, 3, 5]))])
            check_search(c, cat, frm, to, d, ret, n, cls, rng.choice(["", "PRICE", "DURATION", "DEPART", "X"]), rng.choice(["", "", "VN", "VJ", "VU", "vn"]))
        elif kind == "C":
            check_compare(c, cat, frm, to, d, n, cls)
        else:
            check_seatmap(c, cat, rng.choice(["1", "5", "20", "100", "211", "901", "906", "909", "0", "abc", "1000"]), cls)


@group("concurrency")
@timeout(20)
def test_many_clients_same_queries(ctx):
    """20 client cùng lúc gửi 30 truy vấn mỗi người: mọi phản hồi đúng và liền mạch"""
    cat = catalog(ctx)
    errors = []
    clients = [hello(ctx, f"C{i}") for i in range(20)]

    def work(i, c):
        try:
            for k in range(30):
                d = date((i + k) % 4)
                check_search(c, cat, "HAN", "SGN", d, "", "1", "ECONOMY", ["PRICE", "DURATION", "DEPART"][k % 3])
                if k % 5 == 0:
                    check_compare(c, cat, "SGN", "HAN", d)
        except Fail as f:
            errors.append(f.message)

    ts = [threading.Thread(target=work, args=(i, c)) for i, c in enumerate(clients)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    if errors:
        raise Fail(WA, errors[0])
