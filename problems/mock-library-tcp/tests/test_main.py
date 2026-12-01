# Thiết kế: docs/TEST-DESIGN.md. Mô hình: judge/runner/suite_library.py; phần chung: judge/runner/suite_exam.py.
import time

from njlib import WA, Fail, cases, group, sample, timeout
import suite_library as L
from suite_exam import ask, check_script, exam_server_suite, hello

ALL = "_"  # mọi tên sách đều chứa '_'


def login(ctx, who="sv01", name=None):
    c = hello(ctx, name or who)
    ask(c, f"LOGIN {who}", "200 OK")
    return c


def script(ctx, cmds, **kw):
    return check_script(ctx, L.Model, cmds, **kw)


def search_all(left):
    return ["200 OK"] + [f"{b}|{t}|{left[b]}" for b, t, _ in L.BOOKS] + ["END"]


INIT = {b: n for b, _, n in L.BOOKS}


@sample
def test_example(ctx):
    """Ví dụ trong đề"""
    c = hello(ctx)
    ask(c, "SEARCH lap", ["200 OK", "B01|Lap_trinh_mang|2", "B05|Lap_trinh_C|2", "END"])
    ask(c, "LOGIN sv01", "200 OK")
    ask(c, "BORROW B02", "200 OK")
    ask(c, "BORROW B02", "409 ALREADY_BORROWED")
    ask(c, "BORROW B05", "200 OK")
    ask(c, "MYBOOKS", ["200 OK", "B02|Mang_may_tinh", "B05|Lap_trinh_C", "END"])
    ask(c, "RETURN B03", "409 NOT_BORROWED")
    ask(c, "QUIT", "200 OK")
    c.expect_closed()


@sample
def test_each_error_code(ctx):
    """Mỗi mã lỗi một lần"""
    c = hello(ctx)
    ask(c, "MYBOOKS", "401 NOT_LOGGED_IN")
    ask(c, "BORROW B01", "401 NOT_LOGGED_IN")
    ask(c, "LOGIN sv33", "403 INVALID_ACCOUNT")
    ask(c, "SEARCH python", "404 NOT_FOUND")
    ask(c, "HELLO", "400 BAD_REQUEST")
    ask(c, "LOGIN sv02", "200 OK")
    ask(c, "BORROW B09", "404 BOOK_NOT_FOUND")
    ask(c, "RETURN B01", "409 NOT_BORROWED")
    for b in ["B01", "B03", "B04"]:
        ask(c, f"BORROW {b}", "200 OK")
    ask(c, "BORROW B01", "409 ALREADY_BORROWED")
    ask(c, "BORROW B05", "403 LIMIT_EXCEEDED")
    d = login(ctx, "sv03")
    ask(d, "BORROW B04", "409 NOT_AVAILABLE")


@group("basic")
def test_search_case_insensitive(ctx):
    """SEARCH không cần đăng nhập, không phân biệt hoa thường, liệt kê theo thứ tự mã sách, số bản hiện tại"""
    script(ctx, ["SEARCH LAP", "SEARCH lAp_TrInH", "SEARCH du_lieu", "SEARCH C", "SEARCH c", "SEARCH _",
                 "SEARCH Lap_trinh_mang", "SEARCH Lap_trinh_mangX", "SEARCH xyz", "SEARCH h"])


@group("basic")
def test_counts_follow_borrow_return(ctx):
    """SEARCH luôn in số bản còn lại hiện tại"""
    script(ctx, ["LOGIN sv01", "BORROW B03", "SEARCH He", "LOGIN sv02", "BORROW B03", "LOGIN sv03", "BORROW B03",
                 "SEARCH _", "LOGIN sv04", "BORROW B03", "LOGIN sv02", "RETURN B03", "SEARCH He",
                 "LOGIN sv04", "BORROW B03", "SEARCH _"])


@group("basic")
def test_mybooks_order(ctx):
    """MYBOOKS theo thứ tự mượn (cũ nhất trước); trả cuốn giữa thì các cuốn còn lại giữ thứ tự; trống là 200 OK + END"""
    script(ctx, ["LOGIN sv07", "MYBOOKS", "BORROW B05", "BORROW B01", "BORROW B03", "MYBOOKS", "RETURN B01", "MYBOOKS",
                 "BORROW B06", "MYBOOKS", "RETURN B05", "RETURN B03", "RETURN B06", "MYBOOKS"])


@group("basic")
def test_loans_belong_to_reader(ctx):
    """Sách mượn gắn với bạn đọc: còn sau khi QUIT, thấy từ kết nối khác cùng tên, không thấy từ tên khác"""
    a = login(ctx, "sv10")
    ask(a, "BORROW B02", "200 OK")
    ask(a, "QUIT", "200 OK")
    a.expect_closed()
    b = login(ctx, "sv11")
    ask(b, "MYBOOKS", ["200 OK", "END"])
    ask(b, "RETURN B02", "409 NOT_BORROWED")
    ask(b, "BORROW B02", "409 NOT_AVAILABLE")
    c = login(ctx, "sv10")
    ask(c, "MYBOOKS", ["200 OK", "B02|Mang_may_tinh", "END"])
    ask(c, "RETURN B02", "200 OK")
    ask(b, "BORROW B02", "200 OK")


@group("basic")
def test_same_reader_two_connections(ctx):
    """Hai kết nối cùng bạn đọc dùng chung danh sách mượn và giới hạn 3 cuốn"""
    a, b = login(ctx, "sv12"), login(ctx, "sv12")
    ask(a, "BORROW B01", "200 OK")
    ask(b, "BORROW B01", "409 ALREADY_BORROWED")
    ask(b, "BORROW B03", "200 OK")
    ask(a, "BORROW B05", "200 OK")
    ask(b, "BORROW B06", "403 LIMIT_EXCEEDED")
    ask(b, "RETURN B01", "200 OK")
    ask(a, "MYBOOKS", ["200 OK", "B03|He_dieu_hanh", "B05|Lap_trinh_C", "END"])


@group("basic")
def test_login_state_per_connection(ctx):
    """Đăng nhập riêng từng kết nối; LOGIN sai giữ nguyên; LOGIN lại để đổi bạn đọc"""
    a, b = hello(ctx, "A"), hello(ctx, "B")
    ask(a, "LOGIN sv01", "200 OK")
    ask(b, "MYBOOKS", "401 NOT_LOGGED_IN")
    ask(a, "BORROW B01", "200 OK")
    ask(a, "LOGIN admin", "403 INVALID_ACCOUNT")
    ask(a, "MYBOOKS", ["200 OK", "B01|Lap_trinh_mang", "END"])
    ask(a, "LOGIN sv02", "200 OK")
    ask(a, "MYBOOKS", ["200 OK", "END"])


@group("basic")
def test_check_priority(ctx):
    """Thứ tự kiểm tra: 400 → 401 → 404 → 409 ALREADY_BORROWED → 403 LIMIT_EXCEEDED → 409 NOT_AVAILABLE"""
    c = hello(ctx)
    ask(c, "BORROW", "400 BAD_REQUEST")
    ask(c, "BORROW B99", "401 NOT_LOGGED_IN")
    ask(c, "RETURN B99", "401 NOT_LOGGED_IN")
    o = login(ctx, "sv20")
    ask(o, "BORROW B02", "200 OK")  # B02 hết bản
    ask(c, "LOGIN sv21", "200 OK")
    ask(c, "BORROW B99", "404 BOOK_NOT_FOUND")
    ask(c, "RETURN B99", "404 BOOK_NOT_FOUND")
    for b in ["B01", "B03", "B04"]:
        ask(c, f"BORROW {b}", "200 OK")
    ask(c, "BORROW B04", "409 ALREADY_BORROWED")  # đã mượn thắng giới hạn
    ask(c, "BORROW B02", "403 LIMIT_EXCEEDED")    # giới hạn thắng hết bản
    ask(c, "RETURN B01", "200 OK")
    ask(c, "BORROW B02", "409 NOT_AVAILABLE")


@group("basic")
def test_quit(ctx):
    """QUIT: 200 OK rồi đóng; QUIT thừa tham số là 400"""
    a = hello(ctx)
    ask(a, "QUIT x", "400 BAD_REQUEST")
    ask(a, "QUIT", "200 OK")
    a.expect_closed()


@group("edge")
@cases("sv01", "sv09", "sv10", "sv19", "sv20", "sv29", "sv30", "sv31", "sv32", title="LOGIN {0}: hợp lệ")
def test_valid_readers(ctx, who):
    c = hello(ctx)
    ask(c, f"LOGIN {who}", "200 OK")
    ask(c, "MYBOOKS", ["200 OK", "END"])


@group("edge")
@cases("sv00", "sv33", "sv99", "sv1", "sv001", "SV01", "Sv01", "sv0a", "sv-1", "sv2*", "xsv01", "sv01x", "user01", "s",
       title="LOGIN {0!r}: 403")
def test_invalid_readers(ctx, who):
    c = hello(ctx)
    ask(c, f"LOGIN {who}", "403 INVALID_ACCOUNT")
    ask(c, "MYBOOKS", "401 NOT_LOGGED_IN")


@group("edge")
def test_book_ids_exact(ctx):
    """Mã sách phân biệt hoa thường, khớp cả chuỗi"""
    script(ctx, ["LOGIN sv01"] + [f"BORROW {b}" for b in ["b01", "B1", "B010", "B01x", "xB01", "B07", "B00", "B"]]
           + [f"RETURN {b}" for b in ["b01", "B010", "B07"]] + ["MYBOOKS"], pipelined=True)


@group("edge")
def test_keyword_edges(ctx):
    """Từ khoá: một ký tự, cả tên sách, dài hơn tên sách, có chữ số, ký tự lạ, rất dài"""
    script(ctx, ["SEARCH a", "SEARCH Z", "SEARCH Cau_truc_du_lieu", "SEARCH CAU_TRUC_DU_LIEU_", "SEARCH 1",
                 "SEARCH B01", "SEARCH _du", "SEARCH ap_t", "SEARCH " + "x" * 900, "SEARCH |", "SEARCH \xe9"],
           pipelined=True)


@group("edge")
def test_token_counts_and_case(ctx):
    """Sai số thành phần, sai hoa thường, lệnh lạ: 400"""
    script(ctx, ["SEARCH", "SEARCH lap trinh", "search lap", "LOGIN", "LOGIN sv01 sv02", "login sv01", "LOGIN sv01",
                 "BORROW", "BORROW B01 B02", "borrow B01", "RETURN", "RETURN B01 1", "MYBOOKS x", "mybooks", "LIST",
                 "MYBOOKS"], pipelined=True)


@group("edge")
def test_all_copies_out_and_back(ctx):
    """Mượn hết mọi bản rồi trả lại: số bản về đúng ban đầu"""
    cmds = []
    holders = []
    k = 1
    for b, _, n in L.BOOKS:
        for _ in range(n):
            who = f"sv{k:02d}"
            cmds += [f"LOGIN {who}", f"BORROW {b}"]
            holders.append((who, b))
            k += 1
    cmds += ["SEARCH _", "LOGIN sv32", "BORROW B03", "BORROW B01"]
    for who, b in holders:
        cmds += [f"LOGIN {who}", f"RETURN {b}", f"RETURN {b}"]
    cmds += ["SEARCH _"]
    script(ctx, cmds, pipelined=True)


# ------------------------------ đồng thời ------------------------------

@group("concurrency")
@timeout(15)
def test_race_last_copy(ctx):
    """32 bạn đọc cùng mượn B02 (chỉ 1 bản): đúng 1 người được"""
    cs = [login(ctx, f"sv{i + 1:02d}") for i in range(32)]
    for c in cs:
        c.send_line("BORROW B02")
    got = [c.recv_line(2) for c in cs]
    ok = sum(g == "200 OK" for g in got)
    if ok != 1 or any(g not in ("200 OK", "409 NOT_AVAILABLE") for g in got):
        raise Fail(WA, f"đúng 1 người phải mượn được B02, thực tế {ok}")
    ask(cs[0], "SEARCH Mang_may", ["200 OK", "B02|Mang_may_tinh|0", "END"])


@group("concurrency")
@timeout(15)
def test_race_reader_limit(ctx):
    """32 kết nối cùng bạn đọc sv05 dồn lệnh mượn cả 6 cuốn: tổng cộng đúng 3 cuốn được mượn"""
    cs = [login(ctx, "sv05", name=f"c{i}") for i in range(32)]
    for i, c in enumerate(cs):
        order = [f"B0{(i + j) % 6 + 1}" for j in range(6)]
        c.send("".join(f"BORROW {b}\n" for b in order))
    ok = 0
    for c in cs:
        for _ in range(6):
            g = c.recv_line(2)
            if g == "200 OK":
                ok += 1
            elif g not in ("409 ALREADY_BORROWED", "403 LIMIT_EXCEEDED", "409 NOT_AVAILABLE"):
                raise Fail(WA, f"phản hồi lạ {g!r}")
    if ok != 3:
        raise Fail(WA, f"sv05 chỉ được mượn tối đa 3 cuốn, thực tế {ok} lệnh BORROW thành công")
    c = cs[0]
    c.send_line("MYBOOKS")
    lines = [c.recv_line(2) for _ in range(5)]
    if lines[0] != "200 OK" or lines[4] != "END" or len({x.split("|")[0] for x in lines[1:4]}) != 3:
        raise Fail(WA, f"MYBOOKS phải có đúng 3 cuốn khác nhau, nhận {lines}")


@group("concurrency")
@timeout(25)
def test_race_copies_invariant(ctx):
    """32 bạn đọc dồn 40 lệnh mượn/trả ngẫu nhiên mỗi người: số bản còn lại + số bản đang được mượn = số bản ban đầu,
    không bạn đọc nào quá 3 cuốn, không sách nào âm"""
    rng = ctx.rng
    cs = [login(ctx, f"sv{i + 1:02d}") for i in range(32)]
    plans = []
    for c in cs:
        plan = [(rng.choice(["BORROW", "BORROW", "RETURN"]), rng.choice(["B01", "B02", "B03", "B04", "B05", "B06"]))
                for _ in range(40)]
        plans.append(plan)
        c.send("".join(f"{a} {b}\n" for a, b in plan))
    held = {}
    for i, (c, plan) in enumerate(zip(cs, plans)):
        mine = []
        for a, b in plan:
            g = c.recv_line(3)
            if g == "200 OK":
                if a == "BORROW":
                    if b in mine or len(mine) >= 3:
                        raise Fail(WA, f"sv{i + 1:02d}: BORROW {b} thành công dù đã mượn / đã đủ 3 cuốn")
                    mine.append(b)
                else:
                    if b not in mine:
                        raise Fail(WA, f"sv{i + 1:02d}: RETURN {b} thành công dù không mượn")
                    mine.remove(b)
        held[i] = mine
    left = dict(INIT)
    for mine in held.values():
        for b in mine:
            left[b] -= 1
    if any(v < 0 for v in left.values()):
        raise Fail(WA, f"có sách bị cho mượn quá số bản: {left}")
    ask(cs[0], "SEARCH _", search_all(left))
    for i in (0, 7, 31):
        ask(cs[i], "MYBOOKS", ["200 OK"] + [f"{b}|{dict((x, t) for x, t, _ in L.BOOKS)[b]}" for b in held[i]] + ["END"])


@group("robust")
def test_rst_keeps_loans(ctx):
    """Client mất kết nối đột ngột sau khi mượn: sách vẫn đang được mượn, chỗ kết nối được trả lại"""
    a = login(ctx, "sv09")
    ask(a, "BORROW B04", "200 OK")
    a.reset()
    time.sleep(0.2)
    b = login(ctx, "sv09")
    ask(b, "MYBOOKS", ["200 OK", "B04|Co_so_du_lieu", "END"])
    ask(b, "SEARCH Co_so", ["200 OK", "B04|Co_so_du_lieu|0", "END"])


globals().update(exam_server_suite(
    L.Model, L.random_line, ping=("MYBOOKS", "401 NOT_LOGGED_IN"), login="LOGIN sv01",
    script=["SEARCH lap", "LOGIN sv01", "BORROW B01", "BORROW B02", "MYBOOKS", "BORROW B09", "RETURN B01", "MYBOOKS",
            "SEARCH xyz", "QUIT"],
    garbage=["BORROW B0\xe9", "SEARCH \xff"]))
