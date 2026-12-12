# Kịch bản đầu-cuối của project: HELLO → REGISTER/LOGIN → SEARCH → BOOK → PAY → IPN có chữ ký → PUSH|ORDER + PUSH|TICKET.
# Server: ./server <cổng> 32 3 server.log 1797355800 <cổng HTTP> <khóa bí mật>
import json
import re
import threading
import time
import urllib.parse

from njlib import WA, Conn, Fail, group, sample, timeout
from suite_flights import NOW, Catalog, vn_day
from suite_proj import HEX32, INT, REST, hello, near_now
from suite_vnpay import SECRET, TMN, ipn_params, signed_query, sign, urlencode

PW = "MatKhau123"
HOLD = 3
CODE = re.compile(r"[A-Z0-9]{6}")


def date(offset):
    import datetime
    return (datetime.date(1970, 1, 1) + datetime.timedelta(days=vn_day(NOW) + offset)).isoformat()


def user(ctx, name):
    c = hello(ctx, name)
    c.call("REGISTER", name, f"{name}@example.com", PW, "", code=100)
    c.call("LOGIN", name, PW, want=[INT, name, "0", HEX32])
    return c


def book(c, fid, n=1, seat=""):
    fields = ["ECONOMY", "a@example.com", str(fid), "", str(n)] + ["Nguyen Van A", "", "", seat, ""] * n
    id = c.send("BOOK", *fields)
    head = c.expect_any(id, 101)
    c.expect_rows(id, int(head[0]))
    return head


def http(ctx, target, method="GET"):
    c = Conn(ctx.port2, "http")
    ctx._conns.append(c)
    c.send(f"{method} {target} HTTP/1.1\r\nHost: x\r\n\r\n")
    raw = c.recv_all_until_close(3.0)
    head, _, body = raw.partition(b"\r\n\r\n")
    return int(head.split()[1]), body


def ipn(ctx, query):
    status, body = http(ctx, "/vnpay/ipn?" + query)
    if status != 200:
        raise Fail(WA, f"IPN phải trả 200, nhận {status}")
    return json.loads(body)["RspCode"]


def pay_link(c, oid):
    f = c.call("PAY", str(oid), want=[None, INT])
    return f[0]


def check_link(link, oid, total):
    """Link phải đúng khuôn VNPAY và chữ ký phải đúng khóa bí mật."""
    base, _, query = link.partition("?")
    if base != "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html":
        raise Fail(WA, f"địa chỉ cổng thanh toán sai: {base!r}")
    data, _, h = query.rpartition("&vnp_SecureHash=")
    if sign(SECRET, data) != h:
        raise Fail(WA, "vnp_SecureHash trong link không khớp HMAC-SHA512 của dữ liệu đã ký")
    params = dict(p.split("=", 1) for p in data.split("&"))
    if params.get("vnp_Amount") != str(total * 100) or not params.get("vnp_TxnRef", "").startswith(f"{oid}-") or params.get("vnp_TmnCode") != TMN:
        raise Fail(WA, f"tham số trong link sai: {params}")
    return params["vnp_TxnRef"]


def paid_ipn(ctx, txn, total, response="00", status="00"):
    oid, created = txn.split("-")
    return signed_query(ipn_params(int(oid), int(created), total, response, status, vnp_TxnRef=txn))


# ---------------------------------------------------------------- mẫu
@sample
def test_full_flow(ctx):
    """Kịch bản đầy đủ: đặt 2 vé, PAY lấy link đã ký, VNPAY gọi IPN → PAID, chủ đơn nhận PUSH|ORDER rồi PUSH|TICKET, ORDER báo PAID"""
    c = user(ctx, "hien01")
    head = book(c, 1, 2)
    oid, total = head[2], int(head[3])
    link = pay_link(c, oid)
    txn = check_link(link, oid, total)
    if ipn(ctx, paid_ipn(ctx, txn, total)) != "00":
        raise Fail(WA, "IPN đúng phải trả 00")
    c.expect_push("ORDER", oid, "PAID", INT, REST)
    c.expect_push("TICKET", head[1], oid, "2", INT)
    c.call("ORDER", oid, want=[oid, "BOOKING", "PAID", str(total), INT, head[1]])
    id = c.send("NOTIFICATIONS", "0")
    h = c.expect_any(id, 101)
    r = c.expect_rows(id, int(h[0]))
    if [x[1] for x in r] != ["ORDER", "TICKET"]:
        raise Fail(WA, f"thông báo {r!r}")


@sample
def test_ipn_bad_requests(ctx):
    """IPN sai chữ ký 97, sai số tiền 04, không có đơn 01 — đơn không đổi"""
    c = user(ctx, "hien01")
    head = book(c, 1)
    oid, total = head[2], int(head[3])
    txn = check_link(pay_link(c, oid), oid, total)
    if ipn(ctx, signed_query(ipn_params(int(oid), int(txn.split("-")[1]), total), "SAI")) != "97":
        raise Fail(WA, "chữ ký sai phải 97")
    if ipn(ctx, paid_ipn(ctx, txn, total + 1)) != "04":
        raise Fail(WA, "sai tiền phải 04")
    if ipn(ctx, signed_query(ipn_params(999, 5, 5))) != "01":
        raise Fail(WA, "đơn không có phải 01")
    c.call("ORDER", oid, want=[oid, "BOOKING", "PENDING_PAYMENT", None, INT, None])


# ---------------------------------------------------------------- cơ bản
@group("basic")
def test_pay_rules(ctx):
    """PAY: gọi lại trả đúng link cũ; đơn của người khác 223; đơn không có 223; id sai 200; đơn đã PAID 225; chưa đăng nhập 305"""
    a, b = user(ctx, "hien01"), user(ctx, "hien02")
    head = book(a, 1)
    oid, total = head[2], int(head[3])
    l1 = pay_link(a, oid)
    if pay_link(a, oid) != l1:
        raise Fail(WA, "PAY lần hai phải trả đúng link cũ")
    b.call("PAY", oid, code=223)
    a.call("PAY", "999", code=223)
    a.call("PAY", "abc", code=200)
    a.call("PAY", code=302)
    if ipn(ctx, paid_ipn(ctx, check_link(l1, oid, total), total)) != "00":
        raise Fail(WA, "IPN")
    a.expect_push("ORDER", oid, "PAID", INT, REST)
    a.expect_push("TICKET", REST)
    a.call("PAY", oid, code=225)
    c = hello(ctx, "khach")
    c.call("PAY", oid, code=305)


@group("basic")
def test_failed_payment_releases_seat(ctx):
    """IPN báo thất bại: đơn FAILED, ghế được nhả cho người khác, chủ đơn nhận PUSH|ORDER|FAILED và không có PUSH|TICKET"""
    a, b = user(ctx, "hien01"), user(ctx, "hien02")
    head = book(a, 907, 1, "10E")
    oid, total = head[2], int(head[3])
    txn = check_link(pay_link(a, oid), oid, total)
    if ipn(ctx, paid_ipn(ctx, txn, total, "24", "02")) != "00":
        raise Fail(WA, "IPN thất bại vẫn trả 00")
    a.expect_push("ORDER", oid, "FAILED", INT, REST)
    book(b, 907, 1, "10E")
    a.expect_silence(0.3)


@group("edge")
@timeout(15)
def test_late_ipn_after_expiry(ctx):
    """Đơn chưa PAY hết hạn sau 3 giây (EXPIRED, PUSH); IPN thành công đến muộn được ghi nhận (00) nhưng đơn vẫn EXPIRED, không PUSH|TICKET; lặp lại trả 02"""
    a = user(ctx, "hien01")
    head = book(a, 1)
    oid, total = head[2], int(head[3])
    created = int(head[4]) - HOLD
    a.expect_push("ORDER", oid, "EXPIRED", INT, REST, timeout=HOLD + 2)
    txn = f"{oid}-{created}"
    q = paid_ipn(ctx, txn, total)
    if ipn(ctx, q) != "00" or ipn(ctx, q) != "02":
        raise Fail(WA, "IPN muộn: lần đầu 00, lần sau 02")
    a.expect_push("ORDER", oid, "EXPIRED", INT, REST)   # thông báo tiền tới muộn, sẽ hoàn
    a.call("ORDER", oid, want=[oid, "BOOKING", "EXPIRED", str(total), INT, head[1]])
    a.call("PAY", oid, code=224)
    a.expect_silence(0.5)


@group("edge")
def test_idempotent_and_offline_owner(ctx):
    """IPN lặp chỉ cấp vé một lần (một PUSH|TICKET); chủ đơn offline: vẫn PAID và thấy thông báo khi đăng nhập lại"""
    a = user(ctx, "hien01")
    head = book(a, 1)
    oid, total = head[2], int(head[3])
    txn = check_link(pay_link(a, oid), oid, total)
    a.close()
    time.sleep(0.2)
    q = paid_ipn(ctx, txn, total)
    codes = [ipn(ctx, q) for _ in range(5)]
    if codes != ["00"] + ["02"] * 4:
        raise Fail(WA, f"{codes}")
    b = hello(ctx, "lai")
    b.call("LOGIN", "hien01", PW, code=100)
    b.call("ORDER", oid, want=[oid, "BOOKING", "PAID", None, INT, None])
    id = b.send("NOTIFICATIONS", "1")
    h = b.expect_any(id, 101)
    r = b.expect_rows(id, int(h[0]))
    if [x[1] for x in r] != ["ORDER", "TICKET"]:
        raise Fail(WA, f"{r!r}")


@group("concurrency")
@timeout(25)
def test_many_users_full_flow(ctx):
    """12 người cùng lúc: đặt, PAY, IPN (từ luồng HTTP riêng), mỗi người nhận đúng PAID + TICKET của mình"""
    users = [user(ctx, f"user{i:02d}") for i in range(12)]
    errors = []

    def flow(i, c):
        try:
            head = book(c, 1 + i, 1)
            oid, total = head[2], int(head[3])
            txn = check_link(pay_link(c, oid), oid, total)
            if ipn(ctx, paid_ipn(ctx, txn, total)) != "00":
                raise Fail(WA, "IPN")
            c.expect_push("ORDER", oid, "PAID", INT, REST, timeout=3)
            c.expect_push("TICKET", head[1], oid, "1", INT, timeout=3)
        except Fail as f:
            errors.append(f.message)

    ts = [threading.Thread(target=flow, args=(i, c)) for i, c in enumerate(users)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    if errors:
        raise Fail(WA, errors[0])
