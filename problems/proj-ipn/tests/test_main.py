# Thư viện: judge/runner/suite_vnpay.py. Server: ./server <cổng HTTP> <khóa bí mật>; đơn mẫu trong orders.txt
import json
import re
import threading
import time

from njlib import WA, Conn, Fail, group, sample, timeout
from suite_vnpay import SECRET, ipn_params, sign, signed_query, urlencode

def load_orders(ctx):
    """id → (giờ tạo, số tiền, số khách, trạng thái đầu) đọc từ orders.txt trong thư mục chạy."""
    out = {}
    for line in ctx.read_file("orders.txt").split("\n"):
        if line.strip() and not line.startswith("#"):
            i, created, amount, pax, status = line.split()
            out[int(i)] = (int(created), int(amount), int(pax), status)
    return out


def http(ctx, target, method="GET", timeout=3.0):
    c = Conn(ctx.port, "http")
    ctx._conns.append(c)
    c.send(f"{method} {target} HTTP/1.1\r\nHost: localhost\r\n\r\n")
    raw = c.recv_all_until_close(timeout)
    head, _, body = raw.partition(b"\r\n\r\n")
    m = re.match(rb"HTTP/1\.[01] (\d{3}) ", head)
    if not m:
        raise Fail(WA, f"phản hồi HTTP sai: {head[:60]!r}")
    return int(m.group(1)), head.decode("latin-1"), body


def ipn(ctx, query):
    status, head, body = http(ctx, "/vnpay/ipn?" + query)
    if status != 200:
        raise Fail(WA, f"IPN phải luôn trả HTTP 200 (VNPAY chỉ đọc RspCode), nhận {status}")
    if "application/json" not in head.lower():
        raise Fail(WA, "IPN phải trả Content-Type application/json")
    try:
        doc = json.loads(body)
    except ValueError:
        raise Fail(WA, f"thân IPN không phải JSON: {body!r}")
    if set(doc) != {"RspCode", "Message"} or not doc["Message"]:
        raise Fail(WA, f"JSON phải có đúng RspCode và Message (không rỗng): {doc!r}")
    return doc["RspCode"]


def state(ctx, oid):
    status, _, body = http(ctx, f"/status?ref={oid}")
    if status != 200:
        raise Fail(WA, f"/status?ref={oid} phải trả 200, nhận {status}")
    return json.loads(body)


def send(ctx, oid, response="00", status="00", amount=None, secret=SECRET, **extra):
    created, total, pax, _ = load_orders(ctx)[oid]
    p = ipn_params(oid, created, total if amount is None else amount, response, status, **extra)
    return ipn(ctx, signed_query(p, secret))


def expect(ctx, oid, want, **kw):
    got = send(ctx, oid, **kw)
    if got != want:
        raise Fail(WA, f"IPN đơn {oid} {kw}: RspCode {got!r}, mong đợi {want!r}")


def expect_state(ctx, oid, status, tickets, refund):
    d = state(ctx, oid)
    if (d.get("status"), d.get("tickets"), d.get("refund")) != (status, tickets, refund):
        raise Fail(WA, f"đơn {oid}: {d!r}, mong đợi status={status} tickets={tickets} refund={refund}")


# ---------------------------------------------------------------- mẫu
@sample
def test_example_success(ctx):
    """Ví dụ trong đề: IPN đúng chữ ký, đúng số tiền cho đơn 1 (2 khách) → RspCode 00, đơn PAID và cấp 2 vé"""
    expect(ctx, 1, "00")
    expect_state(ctx, 1, "PAID", 2, 0)


@sample
def test_example_each_code(ctx):
    """Mỗi RspCode một lần: 97 sai chữ ký, 01 không có đơn, 04 sai số tiền, 02 đã xác nhận, 00 thành công"""
    created, total, pax, _ = load_orders(ctx)[2]
    good = ipn_params(2, created, total)
    if ipn(ctx, signed_query(good, "KHOA-SAI")) != "97":
        raise Fail(WA, "chữ ký sai phải trả 97")
    if ipn(ctx, signed_query(ipn_params(999, 1, 1))) != "01":
        raise Fail(WA, "đơn không có phải trả 01")
    if ipn(ctx, signed_query(ipn_params(2, created, total + 1))) != "04":
        raise Fail(WA, "sai số tiền phải trả 04")
    expect(ctx, 2, "00")
    expect(ctx, 2, "02")


# ---------------------------------------------------------------- cơ bản
@group("basic")
def test_failure_codes_mark_failed(ctx):
    """vnp_ResponseCode khác 00 hoặc vnp_TransactionStatus khác 00: đơn FAILED, không cấp vé, RspCode vẫn 00 (đã nhận tin)"""
    expect(ctx, 1, "00", response="24")
    expect_state(ctx, 1, "FAILED", 0, 0)
    expect(ctx, 2, "00", status="02")
    expect_state(ctx, 2, "FAILED", 0, 0)
    expect(ctx, 3, "00", response="07", status="01")
    expect_state(ctx, 3, "FAILED", 0, 0)


@group("basic")
def test_verifying_order_can_be_paid(ctx):
    """Đơn VERIFYING (đã quá hạn, đang chờ đối soát) vẫn nhận IPN thành công: PAID và cấp đủ vé (3)"""
    expect(ctx, 3, "00")
    expect_state(ctx, 3, "PAID", 3, 0)


@group("basic")
def test_idempotent_ten_times(ctx):
    """IPN lặp 10 lần: lần đầu 00, các lần sau 02; số vé chỉ cấp một lần"""
    codes = [send(ctx, 1) for _ in range(10)]
    if codes != ["00"] + ["02"] * 9:
        raise Fail(WA, f"RspCode {codes}")
    expect_state(ctx, 1, "PAID", 2, 0)


@group("basic")
def test_already_paid_seed(ctx):
    """Đơn đã PAID từ đầu (6): IPN trả 02, số vé không đổi (0 vì dữ liệu mẫu chưa cấp)"""
    expect(ctx, 6, "02")
    expect_state(ctx, 6, "PAID", 0, 0)


@group("basic")
def test_late_payment_after_expired(ctx):
    """IPN thành công tới sau khi đơn EXPIRED (4): ghi nhận tiền, tạo yêu cầu hoàn 100%, KHÔNG cấp vé; IPN lặp trả 02"""
    expect(ctx, 4, "00")
    expect_state(ctx, 4, "EXPIRED", 0, 1200000)
    expect(ctx, 4, "02")
    expect_state(ctx, 4, "EXPIRED", 0, 1200000)


@group("basic")
def test_late_payment_after_failed(ctx):
    """Tương tự với đơn FAILED (5): hoàn 100%, không cấp vé, không hồi sinh đơn"""
    expect(ctx, 5, "00")
    expect_state(ctx, 5, "FAILED", 0, 1200000)
    expect(ctx, 5, "02")


@group("basic")
def test_failure_ipn_on_terminal_orders(ctx):
    """IPN thất bại tới cho đơn đã EXPIRED/FAILED/PAID: 02 và không đổi gì; sau đó IPN thành công cho đơn EXPIRED vẫn được ghi nhận hoàn tiền"""
    expect(ctx, 4, "02", response="24")
    expect(ctx, 5, "02", response="24")
    expect(ctx, 6, "02", response="24")
    expect_state(ctx, 4, "EXPIRED", 0, 0)
    expect(ctx, 4, "00")
    expect_state(ctx, 4, "EXPIRED", 0, 1200000)


# ---------------------------------------------------------------- thứ tự kiểm tra
@group("edge")
def test_signature_checked_first(ctx):
    """Chữ ký sai là 97 dù các điều kiện khác cũng sai (đơn không có, sai số tiền): chữ ký kiểm tra đầu tiên"""
    created, total, pax, _ = load_orders(ctx)[1]
    for p in (ipn_params(999, 1, 5), ipn_params(1, created, total + 5), ipn_params(1, created, total), ipn_params(6, 1797300600, 3000000)):
        if ipn(ctx, signed_query(p, SECRET + "x")) != "97":
            raise Fail(WA, f"chữ ký sai phải trả 97: {p}")
    expect_state(ctx, 1, "PENDING_PAYMENT", 0, 0)


@group("edge")
def test_signature_failures(ctx):
    """97: sửa số tiền/mã đơn/mã phản hồi sau khi ký, thiếu chữ ký, chữ ký sai độ dài, query rỗng, không có '=', % hỏng"""
    created, total, pax, _ = load_orders(ctx)[1]
    q = signed_query(ipn_params(1, created, total))
    bad = [q.replace("vnp_ResponseCode=00", "vnp_ResponseCode=24"), q.replace("vnp_TxnRef=1-", "vnp_TxnRef=2-"), q.replace("vnp_Amount=250000000", "vnp_Amount=100"),
           q.split("&vnp_SecureHash=")[0], q[:-1], q + "0", q + "&extra=1", "", "abc", "vnp_SecureHash=" + "0" * 128, "a=%zz&" + q, q.replace("NCB", "NC%")]
    for b in bad:
        got = ipn(ctx, b)
        if got != "97":
            raise Fail(WA, f"{b[:80]!r}: mong đợi 97, nhận {got}")
    expect_state(ctx, 1, "PENDING_PAYMENT", 0, 0)


@group("edge")
def test_signature_variants_accepted(ctx):
    """Chữ ký in hoa, vnp_SecureHashType, thứ tự tham số đảo lộn, tham số lạ nằm trong chữ ký, %20 hay + cho khoảng trắng: đều chấp nhận"""
    import random
    rng = random.Random(5)
    created, total, pax, _ = load_orders(ctx)[1]
    if ipn(ctx, signed_query(ipn_params(1, created, total, vnp_Extra="x y ~ é"), upper=True, hash_type=True, shuffle=rng)) != "00":
        raise Fail(WA, "IPN hợp lệ (hoa, có HashType, đảo thứ tự, tham số lạ) phải được chấp nhận")
    created2, total2, _, _ = load_orders(ctx)[2]
    p = ipn_params(2, created2, total2)
    q = signed_query(p).replace("Thanh+toan+don+2", "Thanh%20toan%20don%202")
    if ipn(ctx, q) != "00":
        raise Fail(WA, "%20 và + đều là khoảng trắng")


@group("edge")
def test_order_lookup_errors_are_01(ctx):
    """01: mã đơn không có, TxnRef sai khuôn (thiếu '-', chữ, rỗng), giờ tạo không khớp, không có TxnRef (chữ ký vẫn đúng)"""
    created, total, pax, _ = load_orders(ctx)[1]
    for ref in ("999-1", "1-%d" % (created + 1), "1", "1-", "-%d" % created, "abc-%d" % created, "1-abc", "1x-%d" % created, "0-0", "", "1-%d-2" % created, " 1-%d" % created):
        p = ipn_params(1, created, total)
        p["vnp_TxnRef"] = ref
        got = ipn(ctx, signed_query(p))
        if got != "01":
            raise Fail(WA, f"TxnRef {ref!r}: mong đợi 01, nhận {got}")
    p = ipn_params(1, created, total)
    del p["vnp_TxnRef"]
    if ipn(ctx, signed_query(p)) != "01":
        raise Fail(WA, "thiếu vnp_TxnRef phải trả 01")
    expect_state(ctx, 1, "PENDING_PAYMENT", 0, 0)


@group("edge")
def test_amount_check_is_04(ctx):
    """04: số tiền lệch dù chỉ 1 đồng, chưa nhân 100, nhân sai, có chữ, thiếu; kiểm tra trước trạng thái (đơn đã PAID mà sai tiền vẫn 04)"""
    created, total, pax, _ = load_orders(ctx)[1]
    for amount in (total * 100 + 1, total * 100 - 1, total, total * 10, 0, "abc", "", "1e8", total * 100 * 2):
        p = ipn_params(1, created, 1)
        p["vnp_Amount"] = str(amount)
        got = ipn(ctx, signed_query(p))
        if got != "04":
            raise Fail(WA, f"vnp_Amount={amount!r}: mong đợi 04, nhận {got}")
    p = ipn_params(1, created, 1)
    del p["vnp_Amount"]
    if ipn(ctx, signed_query(p)) != "04":
        raise Fail(WA, "thiếu vnp_Amount phải trả 04")
    expect(ctx, 1, "00")
    expect(ctx, 1, "04", amount=total + 1)
    expect(ctx, 1, "02")
    expect(ctx, 6, "04", amount=1)
    expect(ctx, 4, "04", amount=5)
    expect_state(ctx, 1, "PAID", 2, 0)


@group("edge")
def test_order_before_amount(ctx):
    """Thứ tự: chữ ký (97) → đơn (01) → số tiền (04) → đã xác nhận (02): đơn không có và sai tiền thì 01"""
    created, total, pax, _ = load_orders(ctx)[1]
    if ipn(ctx, signed_query(ipn_params(777, created, 1))) != "01":
        raise Fail(WA, "đơn không có + sai tiền phải trả 01")
    if ipn(ctx, signed_query(ipn_params(1, created + 5, 1))) != "01":
        raise Fail(WA, "giờ tạo sai + sai tiền phải trả 01")


@group("edge")
def test_missing_result_fields_count_as_failure(ctx):
    """Thiếu vnp_ResponseCode hoặc vnp_TransactionStatus (chữ ký vẫn đúng) thì coi như không thành công: đơn FAILED"""
    created, total, pax, _ = load_orders(ctx)[1]
    p = ipn_params(1, created, total)
    del p["vnp_ResponseCode"]
    if ipn(ctx, signed_query(p)) != "00":
        raise Fail(WA, "vẫn trả 00")
    expect_state(ctx, 1, "FAILED", 0, 0)
    created, total, pax, _ = load_orders(ctx)[2]
    p = ipn_params(2, created, total)
    del p["vnp_TransactionStatus"]
    ipn(ctx, signed_query(p))
    expect_state(ctx, 2, "FAILED", 0, 0)


@group("edge")
def test_http_framing(ctx):
    """JSON đúng khuôn, 404/405 cho đường dẫn và phương thức lạ; /status của đơn không có là 404"""
    status, head, body = http(ctx, "/vnpay/ipn?x=1")
    if status != 200 or json.loads(body)["RspCode"] != "97":
        raise Fail(WA, f"{status} {body!r}")
    if http(ctx, "/nope")[0] != 404 or http(ctx, "/vnpay/ipn", method="POST")[0] != 405 or http(ctx, "/status?ref=99999")[0] != 404:
        raise Fail(WA, "404/405 sai")


@group("robust")
def test_log_has_no_query_or_hash(ctx):
    """Log không chứa query của IPN (chữ ký, số tiền, mã giao dịch)"""
    created, total, pax, _ = load_orders(ctx)[1]
    q = signed_query(ipn_params(1, created, total))
    ipn(ctx, q)
    time.sleep(0.3)
    log = ctx.read_file("server.log")
    h = q.split("vnp_SecureHash=")[1]
    for bad in (h[:20], "vnp_", "TxnRef", "250000000", "NCB"):
        if bad in log:
            raise Fail(WA, f"log chứa {bad!r}")


# ---------------------------------------------------------------- đồng thời
@group("concurrency")
@timeout(20)
def test_parallel_duplicates_one_winner(ctx):
    """20 IPN giống hệt nhau đến cùng lúc: đúng một 00, còn lại 02; vé chỉ cấp một lần"""
    results = []
    barrier = threading.Barrier(20)
    created, total, pax, _ = load_orders(ctx)[3]
    q = signed_query(ipn_params(3, created, total))

    def go():
        barrier.wait()
        results.append(ipn(ctx, q))

    ts = [threading.Thread(target=go) for _ in range(20)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    if sorted(results) != ["00"] + ["02"] * 19:
        raise Fail(WA, f"kết quả {sorted(results)}")
    expect_state(ctx, 3, "PAID", 3, 0)


@group("concurrency")
@timeout(20)
def test_parallel_different_orders(ctx):
    """30 IPN cho 30 đơn khác nhau cùng lúc: tất cả 00 và mỗi đơn cấp đúng số vé của nó"""
    orders = load_orders(ctx)
    ids = list(range(11, 41))
    results = {}
    barrier = threading.Barrier(len(ids))

    def go(oid):
        barrier.wait()
        results[oid] = send(ctx, oid)

    ts = [threading.Thread(target=go, args=(i,)) for i in ids]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    if set(results.values()) != {"00"}:
        raise Fail(WA, f"kết quả {results}")
    for oid in ids:
        expect_state(ctx, oid, "PAID", orders[oid][2], 0)
