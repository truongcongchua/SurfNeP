# Thiết kế: docs/TEST-DESIGN.md. Mô hình chuẩn: judge/runner/suite_order.py. Server cố định tối đa 32 client.
import time

from njlib import BLOCKED, LIMIT, WA, Fail, cases, group, sample, timeout
import suite_order as O

PRICE = {pid: price for pid, _, price, _ in O.PRODUCTS}
STOCK0 = {pid: st for pid, _, _, st in O.PRODUCTS}


def hello(ctx, name=None):
    c = ctx.connect(name=name)
    c.expect_line("200 OK", timeout=1.5)
    return c


def ask(c, cmd, want, timeout=1.5):
    """Gửi một lệnh, mong đợi một dòng (str) hoặc nhiều dòng (list)."""
    c.send_line(cmd)
    for w in [want] if isinstance(want, str) else want:
        c.expect_line(w, timeout)


def user(ctx, name="user01"):
    c = hello(ctx, name)
    ask(c, f"LOGIN {name}", "200 OK")
    return c


def busy(ctx, name="busy"):
    c = ctx.connect(name=name)
    c.expect_line("503 SERVER_BUSY", timeout=1.5)
    c.expect_closed(timeout=1.5)


def lines_of(stock):
    return O.list_lines(stock)


def check_script(ctx, cmds, c=None, m=None, conn=None, pipelined=False):
    """Chạy các lệnh trên một kết nối, so từng phản hồi với mô hình. pipelined: gửi dồn một lần."""
    c = c or hello(ctx)
    m, conn = m or O.Model(), conn if conn is not None else {}
    want_all = []
    for x in cmds:
        want, quit_ = m.run(conn, x)
        want_all.append((x, want, quit_))
        if quit_:
            break
    if pipelined:
        c.send("".join(x + "\n" for x, _, _ in want_all))
    for x, want, quit_ in want_all:
        if not pipelined:
            c.send_line(x)
        for w in want:
            try:
                c.expect_line(w, 2.0)
            except Fail as f:
                raise Fail(f.verdict, f"lệnh {x!r}: {f.message}")
        if quit_:
            c.expect_closed(timeout=1.5)
    return c


# ============================== sample / basic ==============================

@sample
def test_example(ctx):
    """Ví dụ trong đề"""
    c = hello(ctx, "A")
    ask(c, "LOGIN user01", "200 OK")
    ask(c, "LIST", ["200 OK", "P01|Mouse|100000|10", "P02|Keyboard|200000|20", "P03|Monitor|2000000|5", "END"])
    ask(c, "ORDER P01 2", "200 OK 200000")
    ask(c, "ORDER P01 20", "409 INSUFFICIENT_STOCK")
    ask(c, "QUIT", "200 OK")
    c.expect_closed()


@sample
def test_each_error_code(ctx):
    """Mỗi mã lỗi một lần"""
    c = hello(ctx)
    ask(c, "LIST", "401 NOT_LOGGED_IN")
    ask(c, "ORDER P01 1", "401 NOT_LOGGED_IN")
    ask(c, "LOGIN root", "403 INVALID_ACCOUNT")
    ask(c, "HELLO", "400 BAD_REQUEST")
    ask(c, "LOGIN user02", "200 OK")
    ask(c, "ORDER P09 1", "404 PRODUCT_NOT_FOUND")
    ask(c, "ORDER P03 6", "409 INSUFFICIENT_STOCK")
    ask(c, "ORDER P03 0", "400 BAD_REQUEST")


@group("basic")
def test_list_follows_orders(ctx):
    """LIST luôn in tồn kho hiện tại, theo thứ tự P01, P02, P03, kể cả khi hết hàng"""
    c = user(ctx)
    check_script(ctx, ["LIST", "ORDER P01 3", "LIST", "ORDER P03 5", "LIST", "ORDER P03 1", "ORDER P02 20", "LIST",
                       "ORDER P01 7", "LIST"], c=c, conn={"user": "user01"})


@group("basic")
def test_order_totals(ctx):
    """Tổng tiền = đơn giá × số lượng cho từng sản phẩm"""
    c = user(ctx)
    for cmd, want in [("ORDER P01 1", "200 OK 100000"), ("ORDER P02 1", "200 OK 200000"), ("ORDER P03 1", "200 OK 2000000"),
                      ("ORDER P01 9", "200 OK 900000"), ("ORDER P02 19", "200 OK 3800000"),
                      ("ORDER P03 4", "200 OK 8000000")]:
        ask(c, cmd, want)
    ask(c, "LIST", lines_of({"P01": 0, "P02": 0, "P03": 0}))


@group("basic")
def test_check_priority(ctx):
    """Thứ tự kiểm tra ORDER: 400 → 401 → 404 → 409"""
    c = hello(ctx)
    ask(c, "ORDER P99 abc", "400 BAD_REQUEST")  # số lượng sai thắng 401 và 404
    ask(c, "ORDER P01 0", "400 BAD_REQUEST")
    ask(c, "ORDER P99 1", "401 NOT_LOGGED_IN")  # 401 thắng 404
    ask(c, "ORDER P01 99", "401 NOT_LOGGED_IN")  # 401 thắng 409
    ask(c, "LOGIN user01", "200 OK")
    ask(c, "ORDER P99 99", "404 PRODUCT_NOT_FOUND")  # 404 thắng 409
    ask(c, "ORDER p01 1", "404 PRODUCT_NOT_FOUND")
    ask(c, "ORDER P01 99", "409 INSUFFICIENT_STOCK")


@group("basic")
def test_login_state_per_connection(ctx):
    """Trạng thái đăng nhập riêng từng kết nối"""
    a, b = hello(ctx, "A"), hello(ctx, "B")
    ask(a, "LOGIN user01", "200 OK")
    ask(b, "LIST", "401 NOT_LOGGED_IN")
    ask(b, "ORDER P01 1", "401 NOT_LOGGED_IN")
    ask(a, "ORDER P01 1", "200 OK 100000")
    c = hello(ctx, "C")
    ask(c, "LIST", "401 NOT_LOGGED_IN")
    ask(b, "LOGIN user02", "200 OK")
    ask(b, "ORDER P01 1", "200 OK 100000")
    ask(c, "ORDER P01 1", "401 NOT_LOGGED_IN")


@group("basic")
def test_shared_account_shared_stock(ctx):
    """Nhiều kết nối dùng chung tài khoản; kho dùng chung cho mọi kết nối"""
    a, b, c = user(ctx, "user05"), user(ctx, "user05"), user(ctx, "user05")
    ask(a, "ORDER P03 2", "200 OK 4000000")
    ask(b, "ORDER P03 2", "200 OK 4000000")
    ask(c, "ORDER P03 2", "409 INSUFFICIENT_STOCK")
    ask(c, "LIST", lines_of({"P01": 10, "P02": 20, "P03": 1}))
    ask(a, "QUIT", "200 OK")
    a.expect_closed()
    ask(b, "LIST", lines_of({"P01": 10, "P02": 20, "P03": 1}))


@group("basic")
def test_failed_login_keeps_state(ctx):
    """LOGIN sai không đổi trạng thái; LOGIN đúng khi đã đăng nhập vẫn đăng nhập"""
    c = hello(ctx)
    ask(c, "LOGIN nobody", "403 INVALID_ACCOUNT")
    ask(c, "LIST", "401 NOT_LOGGED_IN")
    ask(c, "LOGIN user01", "200 OK")
    ask(c, "LOGIN user99", "403 INVALID_ACCOUNT")
    ask(c, "ORDER P01 1", "200 OK 100000")
    ask(c, "LOGIN user02", "200 OK")
    ask(c, "ORDER P01 1", "200 OK 100000")


@group("basic")
def test_quit(ctx):
    """QUIT: 200 OK rồi đóng, không cần đăng nhập; QUIT thừa tham số là 400"""
    a = hello(ctx)
    ask(a, "QUIT x", "400 BAD_REQUEST")
    ask(a, "QUIT", "200 OK")
    a.expect_closed()
    b = user(ctx)
    ask(b, "QUIT", "200 OK")
    b.expect_closed()


# ================================= edge =================================

@group("edge")
@cases("user01", "user09", "user10", "user19", "user20", "user29", "user30", "user32", title="LOGIN {0!r}: hợp lệ")
def test_valid_users(ctx, name):
    c = hello(ctx)
    ask(c, f"LOGIN {name}", "200 OK")
    ask(c, "ORDER P01 1", "200 OK 100000")


@group("edge")
@cases("user00", "user33", "user99", "user1", "user001", "user011", "user", "User01", "USER01", "user0a", "usera1",
       "user-1", "user2*", "user0:", "xuser01", "user01x", "admin", "u", "1", "usér01",
       title="LOGIN {0!r}: 403")
def test_invalid_users(ctx, name):
    c = hello(ctx)
    ask(c, f"LOGIN {name}", "403 INVALID_ACCOUNT")
    ask(c, "LIST", "401 NOT_LOGGED_IN")


@group("edge")
def test_qty_boundaries(ctx):
    """Số lượng ở biên: 0, 1, đúng tồn kho, tồn kho+1, 9 chữ số, 10 chữ số, số 0 đứng đầu, ký tự lạ"""
    check_script(ctx, ["LOGIN user01"] + [f"ORDER P01 {q}" for q in
                                           ["0", "00", "000000000", "-1", "+1", "1x", "x1", "1.0", "1e1", "0x5", "5\xb2",
                                            "999999999", "1000000000", "0000000001", "00000000001", "11", "11111111111111",
                                            "10", "1", "01", "10"]] + ["LIST"], pipelined=True)


@group("edge")
def test_exact_stock_then_empty(ctx):
    """Mua đúng bằng tồn kho: thành công; sau đó hết hàng (vẫn có trong LIST với tồn kho 0)"""
    check_script(ctx, ["LOGIN user01", "ORDER P03 5", "ORDER P03 1", "ORDER P03 5", "LIST", "ORDER P01 10", "ORDER P01 1",
                       "ORDER P02 20", "ORDER P02 1", "LIST"])


@group("edge")
def test_big_qty_no_overflow(ctx):
    """Số lượng 9 chữ số (999999999) vẫn phải đọc đúng để so sánh với tồn kho"""
    check_script(ctx, ["LOGIN user01", "ORDER P03 999999999", "ORDER P01 100000000", "ORDER P02 2000000000",
                       "ORDER P01 4294967296", "ORDER P03 99999999999999999999", "LIST"])


@group("edge")
def test_failed_order_keeps_stock(ctx):
    """Đặt hàng thất bại (mọi loại lỗi) không làm đổi tồn kho"""
    check_script(ctx, ["LOGIN user01", "ORDER P01 11", "ORDER P01 x", "ORDER P09 1", "ORDER P01 0", "ORDER P01", "LIST",
                       "ORDER P01 10", "LIST"])


@group("edge")
def test_token_counts_and_unknown(ctx):
    """Sai số thành phần và lệnh lạ đều là 400, kể cả khi đã đăng nhập hay chưa"""
    cmds = ["LOGIN", "LOGIN user01 x", "LIST x", "ORDER", "ORDER P01", "ORDER P01 1 1", "QUIT x", "HELLO", "LISTX",
            "LOGINN user01", "ORDERR P01 1", "QUITT", "BUY P01 1", "LOGOUT", "x", "1", "login user01", "list", "order P01 1",
            "Login user01", "LOGIN user01", "LIST x", "ORDER", "ORDER P01", "ORDER P01 1 1", "HELLO", "list", "order P01 1",
            "LIST"]
    check_script(ctx, cmds, pipelined=True)


@group("edge")
def test_product_ids(ctx):
    """Mã sản phẩm phân biệt hoa thường và phải khớp cả chuỗi (P010, P01x, p01 đều là 404)"""
    pids = ["P01", "P02", "P03", "P04", "P00", "P1", "P010", "p01", "PO1", "P01x", "xP01", "P-1", "P", "01"]
    check_script(ctx, ["LOGIN user01"] + [f"ORDER {p} 1" for p in pids] + ["LIST"], pipelined=True)


@group("edge")
def test_blank_line_is_bad_request(ctx):
    """Dòng trống là 400 (kể cả khi chưa đăng nhập)"""
    check_script(ctx, ["", "LOGIN user01", "", "LIST", ""], pipelined=True)


@group("edge")
def test_long_arguments(ctx):
    """Tham số dài tới ~900 byte vẫn được trả đúng mã"""
    check_script(ctx, ["LOGIN " + "u" * 900, "LOGIN user01", "ORDER " + "P" * 900 + " 1", "ORDER P01 " + "9" * 900,
                       "ORDER P01 " + "1" * 10, "LIST"], pipelined=True)


# ================================= stream =================================

@group("stream")
def test_framing_byte_by_byte(ctx):
    """Lệnh bị cắt vụn từng byte"""
    c = hello(ctx)
    for cmd, want in [("LOGIN user01", "200 OK"), ("ORDER P02 3", "200 OK 600000"), ("LIST", None), ("QUIT", "200 OK")]:
        c.send_slowly(cmd + "\n", chunk=1, delay=0.005)
        if want:
            c.expect_line(want)
        else:
            for w in lines_of({"P01": 10, "P02": 17, "P03": 5}):
                c.expect_line(w)
    c.expect_closed()


@group("stream")
def test_pipelined_in_one_send(ctx):
    """Hàng chục lệnh dính nhau trong một lần gửi"""
    cmds = ["LIST", "LOGIN user01", "LIST"] + ["ORDER P01 1"] * 12 + ["ORDER P02 4", "LIST", "ORDER P03 5", "LIST", "QUIT"]
    check_script(ctx, cmds, pipelined=True)


@group("stream")
def test_crlf_everywhere(ctx):
    """Mọi lệnh kết thúc bằng CRLF"""
    c = hello(ctx)
    c.send("LOGIN user01\r\nORDER P01 2\r\nORDER P01 x\r\nLIST\r\nQUIT\r\n")
    c.expect_lines(["200 OK", "200 OK 200000", "400 BAD_REQUEST"] + lines_of({"P01": 8, "P02": 20, "P03": 5}) + ["200 OK"])
    c.expect_closed()


@group("stream")
def test_half_line_then_rest(ctx):
    """Nửa lệnh, nghỉ, rồi nửa còn lại; lệnh cuối chưa có \\n thì chưa được xử lý"""
    c = hello(ctx)
    c.send("LOG")
    time.sleep(0.15)
    c.send("IN user0")
    time.sleep(0.15)
    c.send("1\nLIS")
    c.expect_line("200 OK")
    c.expect_silence(0.2)
    c.send("T\n")
    c.expect_lines(lines_of(STOCK0))


@group("stream")
@timeout(12)
def test_random_fragments_vs_model(ctx):
    """400 lệnh ngẫu nhiên cắt thành mảnh 1–20 byte, so với mô hình"""
    rng = ctx.rng
    m, conn = O.Model(), {}
    c = hello(ctx)
    cmds = [O.random_line(rng) for _ in range(400)]
    cmds = [x for x in cmds if x != "QUIT"] + ["QUIT"]
    wants = []
    for x in cmds:
        wants.append((x, m.run(conn, x)[0]))
    c.send_chunks("".join(x + "\n" for x in cmds), rng, 1, 20, delay=0)
    for x, want in wants:
        for w in want:
            try:
                c.expect_line(w, 2.0)
            except Fail as f:
                raise Fail(f.verdict, f"lệnh {x!r}: {f.message}")
    c.expect_closed()


# ================================ concurrency ================================

@group("concurrency")
@timeout(15)
def test_limit_32(ctx):
    """Đủ 32 kết nối: kết nối thứ 33 nhận 503 SERVER_BUSY rồi bị đóng; client cũ không bị ảnh hưởng"""
    cs = [hello(ctx, f"C{i}") for i in range(32)]
    with ctx.verdict(LIMIT):
        for k in range(3):
            busy(ctx, f"X{k}")
    for i in (0, 15, 31):
        ask(cs[i], "LIST", "401 NOT_LOGGED_IN")


@group("concurrency")
@timeout(15)
def test_slot_released(ctx):
    """Chỗ được trả lại khi client QUIT, đóng, hoặc bị reset; kết nối bị 503 không chiếm chỗ"""
    cs = [hello(ctx, f"C{i}") for i in range(32)]
    with ctx.verdict(LIMIT):
        busy(ctx)
    ask(cs[0], "QUIT", "200 OK")
    cs[0].expect_closed()
    time.sleep(0.15)
    with ctx.verdict(LIMIT):
        n1 = hello(ctx, "N1")
        busy(ctx)
        busy(ctx)
    cs[1].close()
    time.sleep(0.15)
    with ctx.verdict(LIMIT):
        n2 = hello(ctx, "N2")
        busy(ctx)
    cs[2].reset()
    time.sleep(0.15)
    with ctx.verdict(LIMIT):
        n3 = hello(ctx, "N3")
        busy(ctx)
    for c in (n1, n2, n3, cs[31]):
        ask(c, "LIST", "401 NOT_LOGGED_IN")


@group("concurrency")
def test_idle_does_not_block(ctx):
    """Client im lặng / gửi dở lệnh không làm treo người khác"""
    idle = hello(ctx, "idle")
    idle.send("LOGIN user0")
    with ctx.verdict(BLOCKED):
        b = hello(ctx, "B")
        ask(b, "LOGIN user02", "200 OK", timeout=0.5)
        ask(b, "ORDER P01 1", "200 OK 100000", timeout=0.5)
    idle.send("3\n")
    idle.expect_line("200 OK")


@group("concurrency")
@timeout(15)
def test_race_last_items(ctx):
    """32 client cùng mua 1 chiếc P03 (còn 5): đúng 5 người thành công, 27 người nhận 409"""
    cs = [user(ctx, f"user{i + 1:02d}") for i in range(32)]
    for c in cs:
        c.send_line("ORDER P03 1")
    got = [c.recv_line(2) for c in cs]
    ok = sum(g == "200 OK 2000000" for g in got)
    bad = [g for g in got if g not in ("200 OK 2000000", "409 INSUFFICIENT_STOCK")]
    if ok != 5 or bad:
        raise Fail(WA, f"đúng 5 người phải mua được P03, thực tế {ok}; phản hồi lạ: {bad[:3]}")
    ask(cs[0], "LIST", lines_of({"P01": 10, "P02": 20, "P03": 0}))


@group("concurrency")
@timeout(15)
def test_race_p02(ctx):
    """32 client cùng mua 1 chiếc P02 (còn 20): đúng 20 thành công"""
    cs = [user(ctx, f"user{i + 1:02d}") for i in range(32)]
    for c in cs:
        c.send_line("ORDER P02 1")
    got = [c.recv_line(2) for c in cs]
    ok = sum(g == "200 OK 200000" for g in got)
    if ok != 20 or any(g not in ("200 OK 200000", "409 INSUFFICIENT_STOCK") for g in got):
        raise Fail(WA, f"đúng 20 người phải mua được P02, thực tế {ok}")
    ask(cs[5], "LIST", lines_of({"P01": 10, "P02": 0, "P03": 5}))


@group("concurrency")
@timeout(15)
def test_race_quantities(ctx):
    """20 client cùng mua 3 chiếc P01 (còn 10): đúng 3 người thành công, còn lại 1 chiếc (không âm, không mất cập nhật)"""
    cs = [user(ctx, f"user{i + 1:02d}") for i in range(20)]
    for c in cs:
        c.send_line("ORDER P01 3")
    got = [c.recv_line(2) for c in cs]
    ok = sum(g == "200 OK 300000" for g in got)
    if ok != 3 or any(g not in ("200 OK 300000", "409 INSUFFICIENT_STOCK") for g in got):
        raise Fail(WA, f"đúng 3 người phải mua được, thực tế {ok}")
    ask(cs[0], "LIST", lines_of({"P01": 1, "P02": 20, "P03": 5}))


@group("concurrency")
@timeout(20)
def test_race_invariant_many_orders(ctx):
    """32 client dồn 60 lệnh ORDER ngẫu nhiên mỗi người: tồn kho cuối = tồn kho đầu − tổng số lượng đã bán, không âm"""
    rng = ctx.rng
    cs = [user(ctx, f"user{i + 1:02d}") for i in range(32)]
    plans = []
    for c in cs:
        plan = [(rng.choice(["P01", "P02", "P03"]), rng.randint(1, 3)) for _ in range(60)]
        plans.append(plan)
        c.send("".join(f"ORDER {p} {q}\n" for p, q in plan))
    sold = {"P01": 0, "P02": 0, "P03": 0}
    for c, plan in zip(cs, plans):
        for p, q in plan:
            g = c.recv_line(3)
            if g == f"200 OK {q * PRICE[p]}":
                sold[p] += q
            elif g != "409 INSUFFICIENT_STOCK":
                raise Fail(WA, f"ORDER {p} {q} nhận {g!r}")
    left = {p: STOCK0[p] - sold[p] for p in sold}
    if any(v < 0 for v in left.values()):
        raise Fail(WA, f"bán vượt tồn kho: đã bán {sold}")
    ask(cs[0], "LIST", lines_of(left))
    # hết hàng thật sự: mỗi mặt hàng còn lại phải ít hơn 1 (vì 32*60 lệnh >> 35 chiếc hàng)
    if any(left[p] != 0 for p in left):
        raise Fail(WA, f"với 1920 lệnh mua, toàn bộ hàng phải bán hết, còn lại {left}")


@group("concurrency")
@timeout(15)
def test_multi_client_random_vs_model(ctx):
    """10 client (nhiều người dùng chung tài khoản) gửi 800 lệnh xen kẽ từng lệnh một, so với mô hình"""
    rng = ctx.rng
    m = O.Model()
    cs = [(hello(ctx, f"C{i}"), {}) for i in range(10)]
    live = list(range(10))
    for _ in range(800):
        if not live:
            break
        i = rng.choice(live)
        c, conn = cs[i]
        x = O.random_line(rng)
        c.send_line(x)
        want, quit_ = m.run(conn, x)
        for w in want:
            try:
                c.expect_line(w, 1.5)
            except Fail as f:
                raise Fail(f.verdict, f"{c.name}: lệnh {x!r}: {f.message}")
        if quit_:
            c.expect_closed()
            live.remove(i)
            cs[i] = (hello(ctx, f"C{i}'"), {})
            live.append(i)


@group("concurrency")
@timeout(15)
def test_all_clients_list_while_ordering(ctx):
    """32 client vừa LIST vừa ORDER dồn dập: mọi LIST có đủ 5 dòng đúng định dạng, END luôn là dòng cuối"""
    cs = [user(ctx, f"user{i + 1:02d}") for i in range(32)]
    for k, c in enumerate(cs):
        c.send("".join("LIST\nORDER P01 1\n" if (j + k) % 2 else "ORDER P02 1\nLIST\n" for j in range(10)))
    for c in cs:
        for _ in range(20):
            first = c.recv_line(3)
            if first == "200 OK" or first.startswith("200 OK "):
                if first == "200 OK":
                    block = [c.recv_line(2) for _ in range(4)]
                    pids = [b.split("|")[0] for b in block[:3]]
                    if pids != ["P01", "P02", "P03"] or block[3] != "END":
                        raise Fail(WA, f"khối LIST sai: {block}")
            elif first != "409 INSUFFICIENT_STOCK":
                raise Fail(WA, f"phản hồi lạ {first!r}")


# ================================== robust ==================================

@group("robust")
def test_rst_keeps_data_and_frees_slot(ctx):
    """Client mất kết nối đột ngột sau khi đã đọc hết phản hồi: kho vẫn giữ thay đổi, chỗ kết nối được trả lại"""
    a = user(ctx, "user01")
    ask(a, "ORDER P03 2", "200 OK 4000000")
    a.reset()
    time.sleep(0.2)
    b = user(ctx, "user01")
    ask(b, "LIST", lines_of({"P01": 10, "P02": 20, "P03": 3}))


@group("robust")
def test_half_close_still_answered(ctx):
    """Client gửi xong rồi đóng chiều gửi (FIN): các lệnh đã gửi vẫn được trả lời, rồi server đóng"""
    c = hello(ctx)
    c.send("LOGIN user01\nORDER P01 1\nLIST\n")
    c.shutdown_write()
    c.expect_lines(["200 OK", "200 OK 100000"] + lines_of({"P01": 9, "P02": 20, "P03": 5}))
    c.expect_closed()


@group("robust")
@timeout(20)
def test_no_fd_leak(ctx):
    """300 lượt kết nối rồi ngắt liên tiếp (bằng QUIT, close, RST); bài nộp chỉ có 256 file descriptor"""
    for i in range(300):
        c = hello(ctx, f"c{i}")
        if i % 3 == 0:
            c.send_line("QUIT")
            c.expect_line("200 OK")
            c.expect_closed()
        elif i % 3 == 1:
            c.close()
        else:
            c.reset()
        if i % 50 == 49:
            time.sleep(0.1)
    c = user(ctx)
    ask(c, "ORDER P01 1", "200 OK 100000")


@group("robust")
def test_connect_and_leave_silently(ctx):
    """Kết nối rồi đóng ngay không gửi gì; gửi dở một lệnh rồi đóng; server vẫn phục vụ tiếp"""
    for i in range(5):
        c = hello(ctx, f"s{i}")
        if i % 2:
            c.send("LOGIN user0")
        c.close()
    time.sleep(0.15)
    c = user(ctx)
    ask(c, "LIST", lines_of(STOCK0))


@group("robust")
def test_binary_garbage(ctx):
    """Byte lạ trong lệnh: 400/403/404 theo luật, server vẫn sống"""
    check_script(ctx, ["\x01\x02\x03", "LOGIN user0\xe9", "LOGIN user01", "ORDER P0\xe9 1", "ORDER P01 \xff", "\x1b[31mLIST",
                       "LIST\x7f", "LIST"], pipelined=True)
    ctx.expect_alive()


@group("regression")
def test_new_connection_not_logged_in(ctx):
    """Kết nối mới (dùng lại chỗ của client cũ đã đăng nhập) phải chưa đăng nhập"""
    for k in range(3):
        a = user(ctx, f"user{k + 1:02d}")
        ask(a, "QUIT", "200 OK")
        a.expect_closed()
        time.sleep(0.05)
        b = hello(ctx, f"moi{k}")
        ask(b, "LIST", "401 NOT_LOGGED_IN")
        ask(b, "ORDER P01 1", "401 NOT_LOGGED_IN")
        b.close()
        time.sleep(0.1)


@group("regression")
def test_new_connection_not_logged_in_full_house(ctx):
    """Như trên, khi đang đủ 32 kết nối và chỗ trống liên tục được dùng lại"""
    cs = [user(ctx, f"user{i + 1:02d}") for i in range(32)]
    for k in range(5):
        cs[k].close()
        time.sleep(0.1)
        n = hello(ctx, f"n{k}")
        ask(n, "LIST", "401 NOT_LOGGED_IN")
        cs[k] = n


# ================================== stress ==================================

@group("stress")
@timeout(30)
def test_long_session_vs_model(ctx):
    """3000 lệnh ngẫu nhiên gửi dồn trên một kết nối, so với mô hình"""
    rng = ctx.rng
    cmds = [x for x in (O.random_line(rng) for _ in range(3000)) if x != "QUIT"]
    check_script(ctx, cmds, pipelined=True)


@group("stress")
@timeout(30)
def test_many_clients_lockstep_vs_model(ctx):
    """32 client xen kẽ 2000 lệnh (từng lệnh một, chờ phản hồi), so với mô hình"""
    rng = ctx.rng
    m = O.Model()
    cs = [(hello(ctx, f"C{i}"), {}) for i in range(32)]
    for _ in range(2000):
        c, conn = rng.choice(cs)
        x = O.random_line(rng)
        if x == "QUIT":
            continue
        c.send_line(x)
        want, _ = m.run(conn, x)
        for w in want:
            try:
                c.expect_line(w, 1.5)
            except Fail as f:
                raise Fail(f.verdict, f"{c.name}: lệnh {x!r}: {f.message}")
