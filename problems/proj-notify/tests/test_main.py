# Thư viện: judge/runner/suite_proj.py, suite_flights.py. Server: ./server <cổng> 32 2 server.log 1797355800
import re
import threading
import time

from njlib import WA, Fail, args, group, sample, timeout
from suite_flights import NOW, Catalog, vn_day
from suite_proj import HEX32, INT, REST, connect, hello, near_now

PW = "MatKhau123"
ADMIN_PW = "Admin@12345"


def date(offset):
    import datetime
    return (datetime.date(1970, 1, 1) + datetime.timedelta(days=vn_day(NOW) + offset)).isoformat()


def catalog(ctx):
    return Catalog(ctx.read_file("flights.txt"))


def user(ctx, name, conn_name=None):
    c = hello(ctx, conn_name or name)
    c.call("REGISTER", name, f"{name}@example.com", PW, "", code=100)
    c.call("LOGIN", name, PW, want=[INT, name, "0", HEX32])
    return c


def login(ctx, name, conn_name=None):
    c = hello(ctx, conn_name or name)
    c.call("LOGIN", name, PW, want=[INT, name, "0", HEX32])
    return c


def register_only(ctx, name):
    c = hello(ctx, "reg-" + name)
    c.call("REGISTER", name, f"{name}@example.com", PW, "", code=100)
    c.close()


def admin(ctx):
    c = hello(ctx, "admin")
    c.call("LOGIN", "admin", ADMIN_PW, want=["1", "admin", "1", HEX32])
    return c


def flight_event(a, fid, kind, new="", reason="Thoi tiet xau", code=100, want=None):
    return a.call("ADMIN_FLIGHT", str(fid), kind, str(new), reason, code=code, want=want)


def notifications(c, unread=1):
    """Trả danh sách ROW (sau id) của NOTIFICATIONS."""
    id = c.send("NOTIFICATIONS", str(unread))
    head = c.expect_any(id, 101)
    return c.expect_rows(id, int(head[0]))


def depart_of(ctx, fid):
    return Catalog(ctx.read_file("flights.txt")).by_id[fid].depart


# ---------------------------------------------------------------- mẫu
@sample
def test_example_delay(ctx):
    """Ví dụ trong đề: admin báo chuyến 1 trễ; hien01 đang online nhận PUSH|FLIGHT ngay; hien02 offline thấy trong NOTIFICATIONS khi đăng nhập lại"""
    a = admin(ctx)
    c1 = user(ctx, "hien01")
    c2 = user(ctx, "hien02")
    c2.close()
    old = depart_of(ctx, 1)
    new = old + 7200
    flight_event(a, 1, "DELAY", new, "Thoi tiet xau", want=["5"])
    c1.expect_push("FLIGHT", "1", "VN100", "DELAY", str(old), str(new), "1", "Thoi tiet xau")
    c2 = login(ctx, "hien02", "hien02-lai")
    rows = notifications(c2, 1)
    if len(rows) != 1 or rows[0][0] != "2" or rows[0][1] != "FLIGHT" or rows[0][3] != "0":
        raise Fail(WA, f"hien02 phải thấy một thông báo FLIGHT chưa đọc với id 2: {rows!r}")


@sample
def test_each_error_code(ctx):
    """Mỗi mã lỗi: 304, 305, 306, 301 (ADMIN_ lạ), 302, 210, 200, 211"""
    c = connect(ctx)
    c.call("ADMIN_FLIGHT", "1", "CANCEL", "", "x", code=304)
    c.call("HELLO", "1", "judge", want=["1.0", near_now, "2"])
    c.call("NOTIFICATIONS", "1", code=305)
    c.call("ADMIN_FLIGHT", "1", "CANCEL", "", "x", code=305)
    u = user(ctx, "hien01")
    u.call("ADMIN_FLIGHT", "1", "CANCEL", "", "x", code=306)
    a = admin(ctx)
    a.call("ADMIN_NOPE", code=301)
    a.call("ADMIN_FLIGHT", "1", code=302)
    flight_event(a, 99999, "CANCEL", "", code=210)
    flight_event(a, 1, "EXPLODE", "", code=200)
    flight_event(a, 3, "CANCEL", "")
    flight_event(a, 3, "CANCEL", "", code=211)


# ---------------------------------------------------------------- cơ bản
@group("basic")
def test_delay_reschedule_cancel_push_fields(ctx):
    """PUSH|FLIGHT|<flight id>|<số hiệu>|<loại>|<giờ đi cũ>|[giờ đi mới]|<notification id>|<lý do>: đủ 3 loại; CANCEL để trống giờ mới"""
    a = admin(ctx)
    c1 = user(ctx, "hien01")
    old1 = depart_of(ctx, 1)
    flight_event(a, 1, "DELAY", old1 + 1800, "Tre 30 phut", want=["5"])
    c1.expect_push("FLIGHT", "1", "VN100", "DELAY", str(old1), str(old1 + 1800), "1", "Tre 30 phut")
    flight_event(a, 1, "RESCHEDULE", old1 - 3600, "Doi lich", want=["5"])
    c1.expect_push("FLIGHT", "1", "VN100", "RESCHEDULE", str(old1 + 1800), str(old1 - 3600), "2", "Doi lich")
    flight_event(a, 1, "CANCEL", "", "Huy chuyen", want=["5"])
    c1.expect_push("FLIGHT", "1", "VN100", "CANCEL", str(old1 - 3600), "", "3", "Huy chuyen")


@group("basic")
def test_only_ticket_holders_notified(ctx):
    """Chỉ người có vé ISSUED trên chuyến đó nhận PUSH và thông báo; vé REFUNDED, người không có vé, admin thì không; mỗi người một tin dù có nhiều vé"""
    a = admin(ctx)
    c1, c2, c3, c4 = (user(ctx, f"hien0{i}") for i in range(1, 5))
    flight_event(a, 1, "CANCEL", "", "Huy chuyen", want=["5"])   # vé 1, 2 (hien01), 3 (hien02), 7 (nguoila chưa đăng ký), 9 (hien03)
    c1.expect_push("FLIGHT", "1", REST)
    c2.expect_push("FLIGHT", "1", REST)
    c3.expect_push("FLIGHT", "1", REST)
    for c in (c1, c2, c3, c4, a):
        c.expect_silence(0.2)
    if [len(notifications(c, 0)) for c in (c1, c2, c3, c4)] != [1, 1, 1, 0]:
        raise Fail(WA, "hien01, hien02, hien03 mỗi người đúng một thông báo; hien04 không có vé trên chuyến 1")


@group("basic")
def test_notification_ids_follow_ticket_file_order(ctx):
    """notification id tăng dần theo thứ tự tạo: người xuất hiện đầu tiên trong tickets.txt nhận id nhỏ nhất (hien01=1, hien02=2, hien03=3)"""
    a = admin(ctx)
    cs = {n: user(ctx, n) for n in ("hien03", "hien02", "hien01")}
    flight_event(a, 1, "CANCEL", "", "x")
    got = {n: int(c.expect_push("FLIGHT", "1", "VN100", "CANCEL", INT, "", INT, "x")[5]) for n, c in cs.items()}
    if got != {"hien01": 1, "hien02": 2, "hien03": 3}:
        raise Fail(WA, f"notification id {got}")


@group("basic")
def test_offline_users_see_notifications(ctx):
    """Người offline không mất thông báo: đăng nhập lại thì thấy trong NOTIFICATIONS; không nhận PUSH cũ"""
    a = admin(ctx)
    u = user(ctx, "hien02")
    u.close()
    time.sleep(0.15)
    flight_event(a, 2, "DELAY", depart_of(ctx, 2) + 600, "Tre 10 phut", want=["1"])
    u2 = login(ctx, "hien02", "lai")
    u2.expect_silence(0.2)
    rows = notifications(u2, 1)
    if len(rows) != 1 or rows[0][1] != "FLIGHT" or rows[0][3] != "0" or "Tre 10 phut" not in rows[0][4] or not re.fullmatch(r"\d{9,11}", rows[0][2]):
        raise Fail(WA, f"thông báo: {rows!r}")


@group("basic")
def test_notifications_list_and_read(ctx):
    """NOTIFICATIONS|<chỉ chưa đọc>: ROW = id, loại, giờ tạo, đã đọc, nội dung; NOTIFY_READ đánh dấu đã đọc"""
    a = admin(ctx)
    u = user(ctx, "hien01")
    flight_event(a, 1, "DELAY", depart_of(ctx, 1) + 60, "L1")
    flight_event(a, 3, "DELAY", depart_of(ctx, 3) + 60, "L2")
    u.expect_push("FLIGHT", "1", REST)
    u.expect_push("FLIGHT", "3", REST)
    rows = notifications(u, 0)
    if [r[0] for r in rows] != ["1", "2"] or any(r[1] != "FLIGHT" or r[3] != "0" for r in rows):
        raise Fail(WA, f"danh sách {rows!r}")
    u.call("NOTIFY_READ", "1")
    rows = notifications(u, 0)
    if [r[3] for r in rows] != ["1", "0"]:
        raise Fail(WA, f"sau NOTIFY_READ 1: {rows!r}")
    if [r[0] for r in notifications(u, 1)] != ["2"]:
        raise Fail(WA, "chỉ chưa đọc phải còn thông báo 2")
    u.call("NOTIFY_READ", "1")   # đánh dấu lại: vẫn OK
    u.call("NOTIFY_READ", "2")
    if notifications(u, 1):
        raise Fail(WA, "đã đọc hết nhưng NOTIFICATIONS|1 vẫn còn dòng")


@group("basic")
def test_notify_read_rules(ctx):
    """NOTIFY_READ thông báo của người khác, không có, sai khuôn đều bị từ chối (200); không đánh dấu hộ người khác"""
    a = admin(ctx)
    u1, u2 = user(ctx, "hien01"), user(ctx, "hien02")
    flight_event(a, 1, "CANCEL", "", "x")
    u1.expect_push("FLIGHT", REST)
    u2.expect_push("FLIGHT", REST)
    u2.call("NOTIFY_READ", "1", code=200)    # của hien01
    u1.call("NOTIFY_READ", "2", code=200)    # của hien02
    for bad in ("0", "99", "abc", "", "-1"):
        u1.call("NOTIFY_READ", bad, code=200)
    if notifications(u1, 1)[0][3] != "0":
        raise Fail(WA, "thông báo của hien01 bị đánh dấu hộ")
    u1.call("NOTIFY_READ", code=302)
    u1.call("NOTIFY_READ", "1", "x", code=302)
    u1.call("NOTIFICATIONS", code=302)
    u1.call("NOTIFICATIONS", "1", "x", code=302)
    for bad in ("2", "", "abc", "-1"):
        u1.call("NOTIFICATIONS", bad, code=200)


@group("basic")
def test_order_expiry_is_a_notification_too(ctx):
    """Thông báo hết hạn đơn (bài proj-seat-hold) cũng nằm trong NOTIFICATIONS với loại ORDER, xen kẽ theo notification id"""
    a = admin(ctx)
    u = user(ctx, "hien01")
    u.send("BOOK", "ECONOMY", "a@example.com", "2", "", "1", "Nguyen", "", "", "", "")
    f = u.read()
    u.expect_rows(f[1], int(f[4]))
    u.expect_push("ORDER", INT, "EXPIRED", "1", REST, timeout=4)
    flight_event(a, 1, "CANCEL", "", "x")
    u.expect_push("FLIGHT", "1", REST)
    rows = notifications(u, 1)
    if [(r[0], r[1]) for r in rows] != [("1", "ORDER"), ("2", "FLIGHT")]:
        raise Fail(WA, f"{rows!r}")


# ---------------------------------------------------------------- quyền và giá trị
@group("edge")
def test_permission_order(ctx):
    """Lệnh ADMIN_*: trạng thái (304/305) → quyền (306, kể cả lệnh lạ hay sai số trường) → tên lệnh (301) → số trường (302)"""
    c = connect(ctx)
    c.call("ADMIN_FLIGHT", code=304)
    c.call("ADMIN_X", code=304)
    c.call("HELLO", "1", "judge", want=["1.0", near_now, "2"])
    c.call("ADMIN_FLIGHT", code=305)
    c.call("ADMIN_X", code=305)
    u = user(ctx, "hien01")
    u.call("ADMIN_FLIGHT", code=306)
    u.call("ADMIN_X", code=306)
    u.call("ADMIN_FLIGHT", "1", "CANCEL", "", "x", code=306)
    a = admin(ctx)
    a.call("ADMIN_X", code=301)
    a.call("ADMIN_FLIGHT", code=302)
    a.call("ADMIN_FLIGHT", "1", "CANCEL", "", "x", "y", code=302)
    a.call("ADMIN_", code=301)
    a.call("admin_flight", code=301)


@group("edge")
def test_admin_value_rules(ctx):
    """Giá trị sai nhận 200: loại lạ, DELAY/RESCHEDULE thiếu giờ mới, DELAY không muộn hơn, RESCHEDULE trùng giờ cũ, CANCEL có giờ mới, lý do rỗng, giờ không phải số"""
    a = admin(ctx)
    old = depart_of(ctx, 2)
    for kind, new, reason in (("explode", "", "x"), ("", "", "x"), ("DELAY", "", "x"), ("RESCHEDULE", "", "x"), ("DELAY", str(old), "x"),
                              ("DELAY", str(old - 1), "x"), ("RESCHEDULE", str(old), "x"), ("CANCEL", str(old + 5), "x"), ("DELAY", str(old + 60), ""),
                              ("DELAY", "abc", "x"), ("DELAY", "-5", "x"), ("DELAY", "0", "x"), ("RESCHEDULE", "0", "x"), ("RESCHEDULE", "12.5", "x"), ("CANCEL", "", "")):
        flight_event(a, 2, kind, new, reason, code=200)
    for bad in ("abc", "", "-1", "1x"):
        a.call("ADMIN_FLIGHT", bad, "CANCEL", "", "x", code=200)
    flight_event(a, 2, "RESCHEDULE", old - 600, "Som hon", want=["1"])    # RESCHEDULE được sớm hơn
    flight_event(a, 2, "DELAY", old + 60, "Tre", want=["1"])               # sau khi dời sớm, DELAY so với giờ mới: old + 60 > old - 600


@group("edge")
def test_not_found_and_cancelled(ctx):
    """Chuyến không có: 210; chuyến đã hủy không đổi được nữa: 211; chuyến không có vé: thành công với 0 vé"""
    a = admin(ctx)
    flight_event(a, 0, "CANCEL", "", code=210)
    flight_event(a, 55555, "DELAY", 1, code=210)
    flight_event(a, 20, "CANCEL", "", "Khong co ve", want=["0"])
    flight_event(a, 20, "CANCEL", "", "Lan hai", code=211)
    flight_event(a, 20, "DELAY", NOW + 99999, code=211)


@group("edge")
def test_reason_escaping(ctx):
    """Lý do có '|', '%' và xuống dòng được thoát khi gửi/nhận: PUSH và thông báo mang đúng chữ gốc; lý do dài 500 byte được, 501 byte bị từ chối"""
    a = admin(ctx)
    u = user(ctx, "hien01")
    reason = "Bao so 9 | mua 100% \nxuong dong"
    flight_event(a, 1, "CANCEL", "", reason, want=["5"])
    f = u.expect_push("FLIGHT", "1", "VN100", "CANCEL", INT, "", "1", reason)
    rows = notifications(u, 1)
    if reason not in rows[0][4]:
        raise Fail(WA, f"nội dung thông báo {rows[0][4]!r} không chứa lý do gốc")
    b = admin(ctx)
    flight_event(b, 3, "DELAY", depart_of(ctx, 3) + 5, "x" * 500, want=["1"])
    flight_event(b, 3, "DELAY", depart_of(ctx, 3) + 10, "x" * 501, code=200)


@group("edge")
def test_flight_status_visible_in_search(ctx):
    """Sau ADMIN_FLIGHT: DELAY đổi giờ đi và trạng thái DELAYED trong SEARCH; RESCHEDULE → RESCHEDULED (không còn được bán); CANCEL → CANCELLED (không còn được bán, BOOK nhận 211)"""
    cat = catalog(ctx)
    a = admin(ctx)
    c = user(ctx, "hien05")

    def listed(day, fid):
        id = c.send("SEARCH", "HAN", "SGN", date(day), "", "1", "ECONOMY", "DEPART", "")
        h = c.expect_any(id, 101)
        return {int(r[1]): r for r in c.expect_rows(id, int(h[0]))}

    f1 = cat.by_id[1]
    day1 = (f1.depart + 25200) // 86400 - vn_day(NOW)
    assert 1 in listed(day1, 1)
    flight_event(a, 1, "DELAY", f1.depart + 600, "Tre", want=["5"])
    row = listed(day1, 1).get(1)
    if row is None or row[7] != str(f1.depart + 600) or row[13] != "DELAYED" or row[8] != str(f1.depart + 600 + f1.minutes * 60):
        raise Fail(WA, f"sau DELAY, SEARCH báo {row!r}")
    flight_event(a, 1, "RESCHEDULE", f1.depart + 1200, "Doi lich", want=["5"])
    if 1 in listed(day1, 1):
        raise Fail(WA, "chuyến RESCHEDULED không còn được bán")
    flight_event(a, 3, "CANCEL", "", "Huy", want=["1"])
    c.call("BOOK", "ECONOMY", "a@example.com", "3", "", "1", "Nguyen", "", "", "", "", code=211)
    c.call("BOOK", "ECONOMY", "a@example.com", "1", "", "1", "Nguyen", "", "", "", "", code=211)


@group("edge")
def test_push_only_to_online_session_owner(ctx):
    """Người có vé bị đá khỏi phiên (đăng nhập nơi khác) chỉ nhận PUSH ở kết nối mới; kết nối cũ đã đóng không nhận gì"""
    a = admin(ctx)
    old = user(ctx, "hien01", "cu")
    new = login(ctx, "hien01", "moi")
    old.expect_push("SESSION", "KICKED", REST)
    old.expect_closed()
    flight_event(a, 1, "CANCEL", "", "x")
    new.expect_push("FLIGHT", "1", REST)


@group("edge")
def test_user_gone_before_event(ctx):
    """Người có vé vừa ngắt kết nối (đóng, RST) ngay trước sự kiện: server không chết vì SIGPIPE, không gửi nhầm cho kết nối khác dùng lại fd"""
    a = admin(ctx)
    u1, u2 = user(ctx, "hien01"), user(ctx, "hien02")
    u1.c.reset()
    u2.close()
    bystander = hello(ctx, "ngoai-cuoc")
    flight_event(a, 1, "CANCEL", "", "x", want=["5"])
    bystander.expect_silence(0.3)
    ctx.expect_alive()
    u1b = login(ctx, "hien01", "lai1")
    if len(notifications(u1b, 1)) != 1:
        raise Fail(WA, "hien01 phải thấy thông báo khi đăng nhập lại")


# ---------------------------------------------------------------- đồng thời
@group("concurrency")
@timeout(20)
def test_crowd_gets_exactly_one_push_each(ctx):
    """25 người cùng có vé trên chuyến 5, đều online: mỗi người nhận đúng một PUSH với notification id khác nhau; admin nhận số vé = 25"""
    a = admin(ctx)
    crowd = [user(ctx, f"crowd{i:02d}") for i in range(1, 26)]
    flight_event(a, 5, "DELAY", depart_of(ctx, 5) + 900, "Tre 15 phut", want=["25"])
    nids = []
    for i, c in enumerate(crowd, 1):
        f = c.expect_push("FLIGHT", "5", None, "DELAY", INT, INT, INT, "Tre 15 phut")
        nids.append(int(f[5]))
    if sorted(nids) != list(range(1, 26)):
        raise Fail(WA, f"notification id {sorted(nids)}")
    for c in crowd:
        c.expect_silence(0.02)


@group("concurrency")
@timeout(20)
def test_push_does_not_break_multiline_responses(ctx):
    """Người nhận PUSH đang tải phản hồi nhiều dòng liên tục trong lúc admin gửi sự kiện: PUSH chỉ nằm giữa các phản hồi, không chen vào giữa các dòng ROW"""
    a = admin(ctx)
    u = user(ctx, "hien01")
    base = depart_of(ctx, 1)
    errors = []

    def events():
        try:
            for k in range(1, 9):
                time.sleep(0.2)
                flight_event(a, 1, "DELAY", base + 60 * k, "L%d" % k)
        except Fail as f:
            errors.append(f.message)

    t = threading.Thread(target=events)
    t.start()
    pushes = 0
    deadline = time.time() + 12
    while (t.is_alive() or pushes < 8) and time.time() < deadline:
        id = u.send("SEATMAP", "909", "ECONOMY")
        while True:
            f = u.read(5.0)
            if f[0] == "PUSH":
                pushes += 1
                continue
            break
        if f[1] != id or f[2] != "101":
            raise Fail(WA, f"mong đợi RES|{id}|101, nhận {f[:3]!r}")
        for k in range(int(f[4])):
            row = u.read(5.0)
            if row[0] != "ROW" or row[1] != id:
                raise Fail(WA, f"dòng {k + 1} của phản hồi {id} là {row[:3]!r}: PUSH chen vào giữa phản hồi nhiều dòng")
    t.join()
    if errors:
        raise Fail(WA, errors[0])
    if pushes != 8:
        raise Fail(WA, f"8 sự kiện nhưng nhận {pushes} tin PUSH")
