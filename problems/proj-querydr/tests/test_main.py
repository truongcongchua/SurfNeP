# Bộ chấm đóng vai cổng VNPAY (querydr). Chương trình: ./reconcile <cổng> <now>; đọc orders.txt trong thư mục chạy.
import json
import os
import time

from njlib import WA, Fail, group, sample, timeout

NOW = 1797400000


def write_orders(ctx, rows):
    """rows: (id, giờ tạo, số tiền, trạng thái, giờ lỗi đầu tiên hoặc '-')"""
    with open(os.path.join(ctx.workdir, "orders.txt"), "w", encoding="utf-8") as fh:
        fh.write("# id giờ-tạo số-tiền trạng-thái giờ-lỗi-đầu-tiên\n")
        for r in rows:
            fh.write(" ".join(str(x) for x in r) + "\n")


def V(i, first="-", created=None, amount=None):
    return (i, created or 1797300000 + i, amount or 100000 * i, "VERIFYING", first)


def run(ctx, srv=None, now=NOW):
    srv = srv or ctx.mock_server()
    return srv, ctx.run_client(srv.port, now)


def read_request(conn, expect_ref=None):
    """Đọc một yêu cầu HTTP của client, kiểm tra khuôn và trả dict JSON của thân."""
    line = conn.recv_line(2.0, expecting="POST /querydr HTTP/1.1")
    if not line.startswith("POST /querydr HTTP/1."):
        raise Fail(WA, f"dòng đầu yêu cầu phải là 'POST /querydr HTTP/1.1', nhận {line!r}")
    headers = {}
    while True:
        h = conn.recv_line(2.0)
        if h == "":
            break
        k, _, v = h.partition(":")
        headers[k.strip().lower()] = v.strip()
    if "json" not in headers.get("content-type", ""):
        raise Fail(WA, f"thiếu Content-Type: application/json ({headers})")
    n = int(headers.get("content-length", "-1"))
    if n < 0:
        raise Fail(WA, "yêu cầu POST phải có Content-Length")
    body = conn.recv_exact(n, 2.0)
    try:
        doc = json.loads(body)
    except ValueError:
        raise Fail(WA, f"thân yêu cầu không phải JSON: {body!r}")
    if doc.get("vnp_Command") != "querydr":
        raise Fail(WA, f"vnp_Command phải là querydr: {doc}")
    if expect_ref is not None and doc.get("vnp_TxnRef") != expect_ref:
        raise Fail(WA, f"vnp_TxnRef {doc.get('vnp_TxnRef')!r}, mong đợi {expect_ref!r}")
    return doc


def reply(conn, body, status="200 OK", extra="", length=None):
    data = body.encode() if isinstance(body, str) else body
    head = f"HTTP/1.1 {status}\r\nContent-Type: application/json\r\nContent-Length: {len(data) if length is None else length}\r\n{extra}Connection: close\r\n\r\n"
    conn.send(head.encode() + data)


def answer(srv, ref, response="00", status="00", **kw):
    conn = srv.accept(timeout=3.0)
    read_request(conn, ref)
    body = json.dumps({"vnp_ResponseCode": response, "vnp_TransactionStatus": status, "vnp_Message": "Query success"})
    reply(conn, body, **kw)
    return conn


def ref(row):
    return f"{row[0]}-{row[1]}"


def finish(ctx, cli, want, timeout=4.0):
    code = cli.wait(timeout)
    if code != 0:
        raise Fail(WA, f"chương trình phải thoát mã 0 (kể cả khi có lỗi mạng), nhận {code}")
    got = [l for l in cli.stdout().strip().split("\n") if l]
    if got != want:
        raise Fail(WA, f"stdout {got!r}, mong đợi {want!r}")


def no_more_connections(srv):
    try:
        srv.accept(timeout=0.4)
    except Fail:
        return
    raise Fail(WA, "client kết nối thêm khi không còn đơn VERIFYING nào")


# ---------------------------------------------------------------- mẫu
@sample
def test_example(ctx):
    """Ví dụ trong đề: một đơn VERIFYING; VNPAY báo giao dịch thành công (00/00) thì đơn thành PAID"""
    rows = [V(55)]
    write_orders(ctx, rows)
    srv, cli = run(ctx)
    answer(srv, ref(rows[0]))
    finish(ctx, cli, ["55 PAID -"])


@sample
def test_network_error_keeps_verifying(ctx):
    """VNPAY đóng kết nối giữa chừng: đơn giữ VERIFYING và ghi nhận giờ lỗi đầu tiên (= now)"""
    rows = [V(7)]
    write_orders(ctx, rows)
    srv, cli = run(ctx)
    conn = srv.accept(timeout=3.0)
    read_request(conn, ref(rows[0]))
    conn.send(b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\n{\"vnp_Resp")
    conn.close()
    finish(ctx, cli, [f"7 VERIFYING {NOW}"])


# ---------------------------------------------------------------- cơ bản
@group("basic")
def test_result_mapping(ctx):
    """00/00 → PAID; 00/01 (chưa thanh toán) → EXPIRED; 00/02 (thất bại) → FAILED; ResponseCode 91 (không có giao dịch) → EXPIRED"""
    rows = [V(1), V(2), V(3), V(4)]
    write_orders(ctx, rows)
    srv, cli = run(ctx)
    answer(srv, ref(rows[0]), "00", "00")
    answer(srv, ref(rows[1]), "00", "01")
    answer(srv, ref(rows[2]), "00", "02")
    answer(srv, ref(rows[3]), "91", "")
    finish(ctx, cli, ["1 PAID -", "2 EXPIRED -", "3 FAILED -", "4 EXPIRED -"])


@group("basic")
def test_unknown_results_are_errors(ctx):
    """Mã lạ (ResponseCode 94/97/99, TransactionStatus 05/07) không đủ để kết luận: giữ VERIFYING và ghi giờ lỗi"""
    rows = [V(1), V(2), V(3), V(4), V(5)]
    write_orders(ctx, rows)
    srv, cli = run(ctx)
    for r, (rc, ts) in zip(rows, (("94", "00"), ("97", "02"), ("99", "01"), ("00", "05"), ("00", "07"))):
        answer(srv, ref(r), rc, ts)
    finish(ctx, cli, [f"{i} VERIFYING {NOW}" for i in range(1, 6)])


@group("basic")
def test_only_verifying_orders_are_queried(ctx):
    """Chỉ đơn VERIFYING được hỏi (đúng thứ tự trong tệp); đơn ở trạng thái khác không bị kết nối và không in ra"""
    rows = [(1, 1797300001, 1000, "PAID", "-"), V(2), (3, 1797300003, 1000, "PENDING_PAYMENT", "-"), (4, 1797300004, 1000, "EXPIRED", "-"), V(5),
            (6, 1797300006, 1000, "FAILED", "-"), (7, 1797300007, 1000, "verifying", "-")]
    write_orders(ctx, rows)
    srv, cli = run(ctx)
    answer(srv, ref(rows[1]))
    answer(srv, ref(rows[4]), "00", "02")
    finish(ctx, cli, ["2 PAID -", "5 FAILED -"])
    no_more_connections(srv)


@group("basic")
def test_request_format(ctx):
    """Yêu cầu là POST /querydr, Content-Type application/json, Content-Length đúng, thân JSON có vnp_Command = querydr và vnp_TxnRef = <id>-<giờ tạo>"""
    rows = [V(12345, created=1797212345), V(9, created=1700000000)]
    write_orders(ctx, rows)
    srv, cli = run(ctx)
    answer(srv, "12345-1797212345")
    answer(srv, "9-1700000000")
    finish(ctx, cli, ["12345 PAID -", "9 PAID -"])


@group("basic")
def test_one_connection_per_order_and_continue_after_error(ctx):
    """Mỗi đơn một kết nối; một đơn lỗi không làm bỏ các đơn sau"""
    rows = [V(1), V(2), V(3)]
    write_orders(ctx, rows)
    srv, cli = run(ctx)
    c = srv.accept(timeout=3.0)
    read_request(c, ref(rows[0]))
    c.close()   # lỗi
    answer(srv, ref(rows[1]))
    c = srv.accept(timeout=3.0)
    read_request(c, ref(rows[2]))
    reply(c, "{not json")
    finish(ctx, cli, [f"1 VERIFYING {NOW}", "2 PAID -", f"3 VERIFYING {NOW}"])


@group("basic")
def test_nothing_to_do(ctx):
    """Không có đơn VERIFYING: không kết nối, không in gì, thoát mã 0"""
    write_orders(ctx, [(1, 1797300001, 1000, "PAID", "-"), (2, 1797300002, 1000, "FAILED", "-")])
    srv, cli = run(ctx)
    finish(ctx, cli, [])
    no_more_connections(srv)


# ---------------------------------------------------------------- lỗi mạng
@group("edge")
def test_connection_refused(ctx):
    """Không kết nối được (cổng đóng): đơn giữ VERIFYING; chương trình không treo và không chết vì SIGPIPE"""
    rows = [V(1), V(2)]
    write_orders(ctx, rows)
    srv = ctx.mock_server()
    port = srv.port
    srv.close()
    cli = ctx.run_client(port, NOW)
    finish(ctx, cli, [f"1 VERIFYING {NOW}", f"2 VERIFYING {NOW}"])


@group("edge")
def test_each_kind_of_bad_reply(ctx):
    """HTTP 500/404, phản hồi rỗng, header cụt, thân cụt, JSON hỏng, thiếu vnp_ResponseCode: đều là lỗi, giữ VERIFYING"""
    kinds = ["500", "404", "empty", "short-head", "short-body", "bad-json", "no-field", "html", "empty-body"]
    rows = [V(i + 1) for i in range(len(kinds))]
    write_orders(ctx, rows)
    srv, cli = run(ctx)
    for kind, row in zip(kinds, rows):
        c = srv.accept(timeout=3.0)
        read_request(c, ref(row))
        if kind == "500":
            reply(c, '{"vnp_ResponseCode":"00","vnp_TransactionStatus":"00"}', status="500 Internal Server Error")
        elif kind == "404":
            reply(c, '{"vnp_ResponseCode":"00","vnp_TransactionStatus":"00"}', status="404 Not Found")
        elif kind == "empty":
            c.close()
            continue
        elif kind == "short-head":
            c.send(b"HTTP/1.1 200 OK\r\nContent-Le")
            c.close()
            continue
        elif kind == "short-body":
            reply(c, '{"vnp_ResponseCode":"00","vnp_Tran', length=80)
            c.close()
            continue
        elif kind == "bad-json":
            reply(c, "<<<>>>")
        elif kind == "no-field":
            reply(c, '{"vnp_Message":"x"}')
        elif kind == "html":
            reply(c, "<html>Service unavailable</html>")
        else:
            reply(c, "")
        time.sleep(0.01)
    finish(ctx, cli, [f"{i + 1} VERIFYING {NOW}" for i in range(len(kinds))])


@group("edge")
@timeout(14)
def test_slow_server_times_out(ctx):
    """VNPAY nhận yêu cầu rồi im lặng: client bỏ cuộc sau khoảng 3 giây (không hơn) và giữ VERIFYING; đơn sau vẫn được hỏi"""
    rows = [V(1), V(2)]
    write_orders(ctx, rows)
    srv, cli = run(ctx)
    t0 = time.monotonic()
    c = srv.accept(timeout=3.0)
    read_request(c, ref(rows[0]))
    time.sleep(3.6)
    waited = time.monotonic() - t0
    c.close()
    answer(srv, ref(rows[1]))
    finish(ctx, cli, [f"1 VERIFYING {NOW}", "2 PAID -"], timeout=3.0)
    if waited < 3.3:
        raise Fail(WA, "bộ chấm đợi chưa đủ lâu")


@group("edge")
@timeout(14)
def test_slow_but_within_limit_is_accepted(ctx):
    """VNPAY trả lời sau 2,2 giây (chưa tới 3 giây) thì vẫn phải được chấp nhận: không bỏ cuộc quá sớm"""
    rows = [V(1)]
    write_orders(ctx, rows)
    srv, cli = run(ctx)
    c = srv.accept(timeout=3.0)
    read_request(c, ref(rows[0]))
    time.sleep(2.2)
    reply(c, '{"vnp_ResponseCode":"00","vnp_TransactionStatus":"00"}')
    finish(ctx, cli, ["1 PAID -"], timeout=3.0)


@group("edge")
@timeout(14)
def test_timeout_is_per_request_not_per_read(ctx):
    """Phản hồi nhỏ giọt từng byte mỗi 0.2 giây vượt tổng 3 giây thì bị bỏ (hạn 3 giây tính cho cả lượt hỏi, không tính cho từng lần đọc)"""
    rows = [V(1)]
    write_orders(ctx, rows)
    srv, cli = run(ctx)
    c = srv.accept(timeout=3.0)
    read_request(c, ref(rows[0]))
    body = '{"vnp_ResponseCode":"00","vnp_TransactionStatus":"00"}'
    head = f"HTTP/1.1 200 OK\r\nContent-Length: {len(body)}\r\n\r\n"
    t0 = time.monotonic()
    try:
        for ch in (head + body):
            c.send(ch)
            time.sleep(0.2)
            if time.monotonic() - t0 > 4.5:
                break
    except Fail:
        pass
    finish(ctx, cli, [f"1 VERIFYING {NOW}"], timeout=1.0)   # đã bỏ cuộc từ giây thứ 3, không phải sau khi dữ liệu ngừng chảy


# ---------------------------------------------------------------- quy tắc 15 phút
@group("edge")
def test_fifteen_minute_rule(ctx):
    """Lỗi liên tục từ giờ lỗi đầu tiên: dưới 900 giây giữ VERIFYING (giữ nguyên giờ lỗi đầu); từ đúng 900 giây trở đi thì EXPIRED"""
    rows = [V(1, first=NOW - 899), V(2, first=NOW - 900), V(3, first=NOW - 901), V(4, first=NOW - 5), V(5, first="-"), V(6, first=NOW - 100000)]
    write_orders(ctx, rows)
    srv = ctx.mock_server()
    port = srv.port
    srv.close()
    cli = ctx.run_client(port, NOW)
    finish(ctx, cli, [f"1 VERIFYING {NOW - 899}", f"2 EXPIRED {NOW - 900}", f"3 EXPIRED {NOW - 901}", f"4 VERIFYING {NOW - 5}", f"5 VERIFYING {NOW}",
                      f"6 EXPIRED {NOW - 100000}"])


@group("edge")
def test_success_after_errors_clears_error_time(ctx):
    """Có kết quả rõ ràng thì xóa giờ lỗi (in '-'), dù đã lỗi quá 15 phút trước đó"""
    rows = [V(1, first=NOW - 5000), V(2, first=NOW - 10), V(3, first=NOW - 5000), V(4, first=NOW - 5000)]
    write_orders(ctx, rows)
    srv, cli = run(ctx)
    answer(srv, ref(rows[0]), "00", "00")
    answer(srv, ref(rows[1]), "00", "02")
    answer(srv, ref(rows[2]), "91", "")
    answer(srv, ref(rows[3]), "00", "01")
    finish(ctx, cli, ["1 PAID -", "2 FAILED -", "3 EXPIRED -", "4 EXPIRED -"])


# ---------------------------------------------------------------- luồng TCP
@group("stream")
def test_reply_split_in_tiny_pieces(ctx):
    """Phản hồi đến từng byte, hoặc header và thân tách nhau: vẫn đọc đúng theo Content-Length"""
    rows = [V(1), V(2), V(3)]
    write_orders(ctx, rows)
    srv, cli = run(ctx)
    body = '{"vnp_ResponseCode":"00","vnp_TransactionStatus":"00"}'
    head = f"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n"
    c = srv.accept(timeout=3.0)
    read_request(c, ref(rows[0]))
    c.send_slowly(head + body, chunk=1, delay=0.004)
    c = srv.accept(timeout=3.0)
    read_request(c, ref(rows[1]))
    c.send(head)
    time.sleep(0.2)
    c.send(body[:10])
    time.sleep(0.2)
    c.send(body[10:])
    c = srv.accept(timeout=3.0)
    read_request(c, ref(rows[2]))
    c.send(head + body)
    finish(ctx, cli, ["1 PAID -", "2 PAID -", "3 PAID -"])


@group("stream")
def test_header_and_json_variants(ctx):
    """Tên header không phân biệt hoa thường (content-length), JSON có khoảng trắng và nhiều trường khác, thân dài vài KB"""
    rows = [V(1), V(2), V(3)]
    write_orders(ctx, rows)
    srv, cli = run(ctx)
    c = srv.accept(timeout=3.0)
    read_request(c, ref(rows[0]))
    body = '{ "vnp_ResponseCode" : "00",\n  "vnp_Message": "ok",  "vnp_TransactionStatus"  :  "02" }'
    c.send(f"HTTP/1.1 200 OK\r\ncontent-length: {len(body)}\r\nX-Other: 1\r\n\r\n{body}")
    c = srv.accept(timeout=3.0)
    read_request(c, ref(rows[1]))
    body = json.dumps({"vnp_Pad": "x" * 3000, "vnp_ResponseCode": "00", "vnp_TransactionStatus": "00", "vnp_Tail": "y" * 500})
    c.send(f"HTTP/1.0 200 OK\r\nCONTENT-LENGTH: {len(body)}\r\n\r\n{body}")
    c = srv.accept(timeout=3.0)
    read_request(c, ref(rows[2]))
    body = '{"vnp_TransactionStatus":"01","vnp_ResponseCode":"00"}'
    c.send(f"HTTP/1.1 200 OK\r\nContent-Length: {len(body)}\r\n\r\n{body}garbage after the body")
    finish(ctx, cli, ["1 FAILED -", "2 PAID -", "3 EXPIRED -"])


# ---------------------------------------------------------------- quy mô
@group("stress")
@timeout(20)
def test_many_orders(ctx):
    """40 đơn VERIFYING với kết quả xen kẽ (đủ loại) và lỗi: in đúng 40 dòng theo thứ tự"""
    rng = ctx.rng
    rows = [V(i + 1) for i in range(40)]
    write_orders(ctx, rows)
    srv, cli = run(ctx)
    want = []
    for r in rows:
        kind = rng.choice(["00/00", "00/01", "00/02", "91", "err", "bad", "00/05"])
        c = srv.accept(timeout=3.0)
        read_request(c, ref(r))
        i = r[0]
        if kind == "err":
            c.close()
            want.append(f"{i} VERIFYING {NOW}")
        elif kind == "bad":
            reply(c, "nonsense")
            want.append(f"{i} VERIFYING {NOW}")
        elif kind == "00/05":
            reply(c, '{"vnp_ResponseCode":"00","vnp_TransactionStatus":"05"}')
            want.append(f"{i} VERIFYING {NOW}")
        elif kind == "91":
            reply(c, '{"vnp_ResponseCode":"91"}')
            want.append(f"{i} EXPIRED -")
        else:
            rc, ts = kind.split("/")
            reply(c, json.dumps({"vnp_ResponseCode": rc, "vnp_TransactionStatus": ts}))
            want.append(f"{i} " + {"00": "PAID", "01": "EXPIRED", "02": "FAILED"}[ts] + " -")
    finish(ctx, cli, want, timeout=6.0)
