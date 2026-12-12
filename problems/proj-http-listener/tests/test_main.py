# Thư viện: judge/runner/suite_proj.py. Server: ./server <cổng ứng dụng> 32 2 server.log 1797355800 <cổng HTTP>
import json
import re
import threading
import time

from njlib import WA, Conn, Fail, group, sample, timeout
from suite_proj import HEX32, INT, REST, connect, hello, near_now

PW = "MatKhau123"
CODE = re.compile(r"[A-Z0-9]{6}")
HOLD = 2


def user(ctx, name):
    c = hello(ctx, name)
    c.call("REGISTER", name, f"{name}@example.com", PW, "", code=100)
    c.call("LOGIN", name, PW, want=[INT, name, "0", HEX32])
    return c


def book(c, fid=1, seat="", n=1):
    pax = ["Nguyen Van A", "", "", seat, ""] * 1
    fields = ["ECONOMY", "a@example.com", str(fid), "", str(n)] + (pax * n)
    id = c.send("BOOK", *fields)
    head = c.expect_any(id, 101)
    rows = c.expect_rows(id, int(head[0]))
    return head, rows


def http_conn(ctx, name="http"):
    c = Conn(ctx.port2, name)
    ctx._conns.append(c)
    return c


def parse_response(raw):
    head, _, body = raw.partition(b"\r\n\r\n")
    lines = head.decode("latin-1").split("\r\n")
    m = re.fullmatch(r"HTTP/1\.[01] (\d{3}) (.*)", lines[0])
    if not m:
        raise Fail(WA, f"dòng trạng thái HTTP sai: {lines[0]!r}")
    headers = {}
    for l in lines[1:]:
        k, _, v = l.partition(":")
        headers[k.strip().lower()] = v.strip()
    return int(m.group(1)), headers, body


def http(ctx, target, method="GET", version="HTTP/1.1", extra="", raw=None, timeout=3.0):
    c = http_conn(ctx)
    c.send(raw if raw is not None else f"{method} {target} {version}\r\nHost: localhost\r\n{extra}\r\n")
    data = c.recv_all_until_close(timeout)
    status, headers, body = parse_response(data)
    if "content-length" not in headers or int(headers["content-length"]) != len(body):
        raise Fail(WA, f"Content-Length {headers.get('content-length')!r} không khớp độ dài thân {len(body)}")
    return status, headers, body


def ipn(ctx, ref, code="00"):
    status, headers, body = http(ctx, f"/vnpay/ipn?ref={ref}&code={code}")
    if status != 200 or "json" not in headers.get("content-type", ""):
        raise Fail(WA, f"IPN phải trả 200 application/json, nhận {status} {headers.get('content-type')!r}")
    try:
        doc = json.loads(body)
    except ValueError:
        raise Fail(WA, f"thân IPN không phải JSON: {body!r}")
    if set(doc) != {"RspCode", "Message"}:
        raise Fail(WA, f"JSON phải có đúng RspCode và Message: {doc!r}")
    return doc["RspCode"]


def order_state(c, oid):
    return c.call("ORDER", str(oid), want=[str(oid), "BOOKING", None, INT, INT, CODE])[2]


# ---------------------------------------------------------------- mẫu
@sample
def test_example_ipn(ctx):
    """Ví dụ trong đề: đặt vé, VNPAY gọi /vnpay/ipn?ref=1&code=00 → đơn PAID, chủ đơn online nhận PUSH|ORDER"""
    c = user(ctx, "hien01")
    head, _ = book(c)
    if ipn(ctx, head[2]) != "00":
        raise Fail(WA, "IPN đúng phải trả RspCode 00")
    c.expect_push("ORDER", head[2], "PAID", "1", REST)
    if order_state(c, head[2]) != "PAID":
        raise Fail(WA, "đơn phải là PAID")


@sample
def test_return_url_changes_nothing(ctx):
    """Return URL (trình duyệt quay về) chỉ hiện trang kết quả, không bao giờ đổi đơn"""
    c = user(ctx, "hien01")
    head, _ = book(c)
    status, headers, body = http(ctx, f"/vnpay/return?ref={head[2]}&code=00")
    if status != 200 or "text/html" not in headers.get("content-type", "") or head[2].encode() not in body:
        raise Fail(WA, f"Return URL phải trả 200 text/html có mã đơn: {status} {headers} {body!r}")
    if order_state(c, head[2]) != "HOLD":
        raise Fail(WA, "Return URL không được đổi trạng thái đơn")
    c.expect_silence(0.3)
    status, headers, body = http(ctx, "/vnpay/return?ref=98765&code=00")
    if status != 200 or b"98765" not in body:
        raise Fail(WA, "trang Return URL phải nhắc mã đơn (kể cả đơn không có)")


# ---------------------------------------------------------------- cơ bản
@group("basic")
def test_ipn_failure_releases_seats(ctx):
    """IPN báo thất bại (code khác 00): đơn FAILED, nhả ghế, chủ đơn nhận PUSH|ORDER|...|FAILED; IPN thành công sau đó không hồi sinh đơn"""
    c = user(ctx, "hien01")
    head, rows = book(c, 907, "10E")
    other = user(ctx, "hien02")
    if ipn(ctx, head[2], "24") != "00":
        raise Fail(WA, "IPN thất bại vẫn phải được xác nhận RspCode 00")
    c.expect_push("ORDER", head[2], "FAILED", INT, REST)
    if order_state(c, head[2]) != "FAILED":
        raise Fail(WA, "đơn phải FAILED")
    book(other, 907, "10E")   # ghế đã được nhả
    if ipn(ctx, head[2], "00") != "02":
        raise Fail(WA, "đơn đã FAILED không được thanh toán lại: RspCode 02")


@group("basic")
def test_ipn_idempotent(ctx):
    """IPN lặp cho đơn đã PAID trả 02, không đẩy PUSH lần hai; đơn PAID giữ ghế mãi (không hết hạn)"""
    c = user(ctx, "hien01")
    head, _ = book(c, 907, "10E")
    codes = [ipn(ctx, head[2]) for _ in range(5)]
    if codes != ["00", "02", "02", "02", "02"]:
        raise Fail(WA, f"RspCode {codes}")
    c.expect_push("ORDER", head[2], "PAID", INT, REST)
    c.expect_silence(0.3)
    time.sleep(HOLD + 0.6)
    if order_state(c, head[2]) != "PAID":
        raise Fail(WA, "đơn PAID không được hết hạn")
    other = user(ctx, "hien02")
    other.call("BOOK", "ECONOMY", "a@example.com", "907", "", "1", "Nguyen", "", "", "10E", "", code=220)
    c.expect_silence(0.1)


@group("basic")
def test_ipn_unknown_or_bad_parameters(ctx):
    """ref không có đơn: 01; thiếu ref/code, ref không phải số: 99 (vẫn HTTP 200)"""
    c = user(ctx, "hien01")
    book(c)
    if ipn(ctx, 999) != "01" or ipn(ctx, 0) != "01":
        raise Fail(WA, "đơn không có phải trả RspCode 01")
    for target in ("/vnpay/ipn", "/vnpay/ipn?ref=1", "/vnpay/ipn?code=00", "/vnpay/ipn?ref=abc&code=00", "/vnpay/ipn?ref=&code=00", "/vnpay/ipn?ref=1&code=",
                   "/vnpay/ipn?ref=-1&code=00", "/vnpay/ipn?ref=1x&code=00", "/vnpay/ipn?foo=1&bar=2"):
        status, headers, body = http(ctx, target)
        if status != 200 or json.loads(body)["RspCode"] != "99":
            raise Fail(WA, f"{target}: mong đợi 200 với RspCode 99, nhận {status} {body!r}")
    if order_state(c, 1) != "HOLD":
        raise Fail(WA, "tham số sai không được đổi đơn")


@group("basic")
def test_ipn_after_expiry(ctx):
    """Đơn đã hết hạn (EXPIRED) không còn được xác nhận ở bước này: RspCode 02, đơn vẫn EXPIRED"""
    c = user(ctx, "hien01")
    head, _ = book(c, 907, "10E")
    c.expect_push("ORDER", head[2], "EXPIRED", INT, REST, timeout=HOLD + 2)
    if ipn(ctx, head[2]) != "02":
        raise Fail(WA, "IPN tới sau khi đơn hết hạn phải trả 02")
    if order_state(c, head[2]) != "EXPIRED":
        raise Fail(WA, "đơn EXPIRED không đổi")
    c.expect_silence(0.2)


@group("basic")
def test_query_is_percent_decoded(ctx):
    """Giá trị trong query được giải mã %XX: ref=%31 là ref=1"""
    c = user(ctx, "hien01")
    head, _ = book(c)
    if ipn(ctx, "%3" + head[2]) != "00":
        raise Fail(WA, "ref=%3<chữ số> phải được giải mã")
    c.expect_push("ORDER", head[2], "PAID", INT, REST)


@group("basic")
def test_owner_offline(ctx):
    """Chủ đơn không online khi IPN tới: đơn vẫn PAID, không PUSH, server không chết"""
    c = user(ctx, "hien01")
    head, _ = book(c)
    c.c.reset()
    time.sleep(0.2)
    if ipn(ctx, head[2]) != "00":
        raise Fail(WA, "IPN vẫn phải xác nhận")
    ctx.expect_alive()
    c2 = hello(ctx, "lai")
    c2.call("LOGIN", "hien01", PW, code=100)
    if order_state(c2, head[2]) != "PAID":
        raise Fail(WA, "đơn phải PAID")


# ---------------------------------------------------------------- HTTP
@group("edge")
def test_http_status_codes(ctx):
    """Đường dẫn lạ 404; phương thức khác GET trên đường dẫn của VNPAY 405 kèm Allow: GET; dòng yêu cầu sai 400; mọi phản hồi có Content-Length và đóng kết nối"""
    status, headers, body = http(ctx, "/")
    if status != 404:
        raise Fail(WA, f"/ phải 404, nhận {status}")
    for target in ("/vnpay", "/vnpay/ipn/", "/vnpay/IPN", "/admin", "/vnpay/ipnx", "/vnpay/return/x"):
        if http(ctx, target)[0] != 404:
            raise Fail(WA, f"{target} phải 404")
    for method in ("POST", "PUT", "DELETE", "HEAD", "OPTIONS"):
        status, headers, body = http(ctx, "/vnpay/ipn?ref=1&code=00", method=method)
        if status != 405 or headers.get("allow") != "GET":
            raise Fail(WA, f"{method} /vnpay/ipn phải 405 với Allow: GET, nhận {status} {headers}")
    status, headers, body = http(ctx, "/nope", method="POST")
    if status != 404:
        raise Fail(WA, "POST vào đường dẫn lạ phải 404 (kiểm tra đường dẫn trước phương thức)")
    for raw in (b"HELLO\r\n\r\n", b"GET\r\n\r\n", b"GET /vnpay/ipn\r\n\r\n", b"GET vnpay/ipn HTTP/1.1\r\n\r\n", b"GET /x FTP/1.0\r\n\r\n", b"\r\n\r\n"):
        status, _, _ = http(ctx, "", raw=raw)
        if status != 400:
            raise Fail(WA, f"{raw!r} phải 400, nhận {status}")


@group("edge")
def test_http_1_0_and_headers(ctx):
    """Chấp nhận HTTP/1.0 và 1.1, bỏ qua các header lạ; dòng đầu mới quyết định; mỗi phản hồi có Content-Type"""
    status, headers, body = http(ctx, "/vnpay/ipn?ref=77&code=00", version="HTTP/1.0")
    if status != 200 or json.loads(body)["RspCode"] != "01":
        raise Fail(WA, f"HTTP/1.0: {status} {body!r}")
    status, headers, body = http(ctx, "/vnpay/ipn?ref=77&code=00", extra="X-Unknown: 1\r\nAccept: */*\r\nUser-Agent: judge\r\n")
    if status != 200 or headers.get("connection", "").lower() != "close":
        raise Fail(WA, f"header lạ: {status} {headers}")


@group("edge")
def test_slow_http_client_bytewise(ctx):
    """Yêu cầu HTTP đến từng byte, và header chia nhiều mảnh cách nhau 0.2 giây: vẫn được xử lý đúng"""
    c = http_conn(ctx)
    c.send_slowly("GET /vnpay/ipn?ref=5&code=00 HTTP/1.1\r\nHost: x\r\n\r\n", chunk=1, delay=0.003)
    status, _, body = parse_response(c.recv_all_until_close(3))
    if status != 200 or json.loads(body)["RspCode"] != "01":
        raise Fail(WA, f"{status} {body!r}")
    d = http_conn(ctx)
    for part in ("GET /vnpay/ret", "urn?ref=5&code=00 HTTP/1.1\r\nHo", "st: x\r\n", "\r\n"):
        d.send(part)
        time.sleep(0.2)
    status, _, body = parse_response(d.recv_all_until_close(3))
    if status != 200:
        raise Fail(WA, f"chia mảnh: {status}")


@group("edge")
def test_header_limit(ctx):
    """Header 8 KB còn nhận được; vượt 8192 byte mà chưa thấy dòng trống: 431 và đóng kết nối (không lưu mãi trong bộ nhớ)"""
    pad = "X-Pad: " + "a" * 7000 + "\r\n"
    status, _, body = http(ctx, "/vnpay/ipn?ref=5&code=00", extra=pad)
    if status != 200:
        raise Fail(WA, f"header 7 KB phải được nhận: {status}")
    c = http_conn(ctx)
    c.send("GET /vnpay/ipn?ref=5&code=00 HTTP/1.1\r\n" + "X-Pad: " + "a" * 9000 + "\r\n")
    data = c.recv_all_until_close(3)
    status, _, _ = parse_response(data)
    if status != 431:
        raise Fail(WA, f"header quá 8192 byte phải trả 431, nhận {status}")


@group("edge")
def test_log_has_no_query_string(ctx):
    """Log mỗi yêu cầu HTTP đúng một dòng 'HTTP <ip:cổng> <phương thức> <đường dẫn> <mã>' và không ghi query string (có thể chứa mã giao dịch, chữ ký)"""
    ipn(ctx, 123456, "00")
    http(ctx, "/vnpay/return?ref=654321&code=00&vnp_SecureHash=deadbeef")
    http(ctx, "/nope?secret=xyz")
    http(ctx, "/vnpay/ipn", method="POST")
    time.sleep(0.3)
    log = ctx.read_file("server.log")
    for bad in ("123456", "654321", "deadbeef", "secret", "xyz", "ref=", "code=", "?"):
        if bad in log.replace("%?", ""):
            raise Fail(WA, f"log chứa {bad!r}, không được ghi query string")
    lines = [l for l in log.split("\n") if " HTTP " in l]
    want = [("GET", "/vnpay/ipn", "200"), ("GET", "/vnpay/return", "200"), ("GET", "/nope", "404"), ("POST", "/vnpay/ipn", "405")]
    got = [tuple(l.split()[-3:]) for l in lines]
    if got != want:
        raise Fail(WA, f"các dòng log HTTP {got}, mong đợi {want}")
    if any(not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d HTTP 127\.0\.0\.1:\d+ [A-Z]+ /\S* \d{3}", l) for l in lines):
        raise Fail(WA, f"khuôn dòng log HTTP sai: {lines[0]!r}")


# ---------------------------------------------------------------- đồng thời
@group("concurrency")
def test_silent_http_clients_do_not_block(ctx):
    """20 client HTTP kết nối rồi im lặng hoặc gửi dở: cổng HTTP vẫn phục vụ người khác, cổng ứng dụng không bị ảnh hưởng"""
    silent = [http_conn(ctx, f"im{i}") for i in range(20)]
    for i, c in enumerate(silent[10:]):
        c.send("GET /vnpay/ipn?ref=1&c")
    with ctx.verdict(__import__("njlib").BLOCKED):
        status, _, body = http(ctx, "/vnpay/ipn?ref=999&code=00", timeout=1.5)
        c = user(ctx, "hien01")
        book(c)
        c.call("PING", want=[near_now], timeout=0.8)
    if status != 200:
        raise Fail(WA, f"HTTP bị chặn: {status}")


@group("robust")
@timeout(15)
def test_silent_http_client_is_dropped(ctx):
    """Client HTTP kết nối mà không gửi gì bị server đóng sau vài giây (không giữ luồng mãi mãi)"""
    c = http_conn(ctx, "im lang")
    t0 = time.time()
    c.expect_closed(timeout=8.0)
    if time.time() - t0 < 1.0:
        raise Fail(WA, "đóng quá sớm: client cần có thời gian gửi yêu cầu")


@group("concurrency")
@timeout(20)
def test_parallel_ipn_one_winner(ctx):
    """20 IPN cùng lúc cho một đơn: đúng một RspCode 00, mười chín 02; chỉ một PUSH; đơn PAID"""
    c = user(ctx, "hien01")
    head, _ = book(c, 907, "10E")
    results = []
    barrier = threading.Barrier(20)

    def go():
        barrier.wait()
        results.append(ipn(ctx, head[2]))

    ts = [threading.Thread(target=go) for _ in range(20)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    if sorted(results) != ["00"] + ["02"] * 19:
        raise Fail(WA, f"kết quả {sorted(results)}")
    c.expect_push("ORDER", head[2], "PAID", INT, REST)
    c.expect_silence(0.3)
    if order_state(c, head[2]) != "PAID":
        raise Fail(WA, "đơn phải PAID")


@group("concurrency")
@timeout(20)
def test_app_and_http_together(ctx):
    """Cổng ứng dụng và cổng HTTP phục vụ đồng thời: 10 người đặt vé liên tục trong lúc 30 yêu cầu HTTP gửi tới"""
    cs = [user(ctx, f"user{i:02d}") for i in range(10)]
    errors = []

    def app(i, c):
        try:
            for k in range(5):
                id = c.send("SEATMAP", "909", "ECONOMY")
                h = c.expect_any(id, 101)
                c.expect_rows(id, int(h[0]))
        except Fail as f:
            errors.append(f.message)

    def web(k):
        try:
            ipn(ctx, 1000 + k)
        except Fail as f:
            errors.append(f.message)

    ts = [threading.Thread(target=app, args=(i, c)) for i, c in enumerate(cs)] + [threading.Thread(target=web, args=(k,)) for k in range(30)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    if errors:
        raise Fail(WA, errors[0])
