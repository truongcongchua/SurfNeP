# Thiết kế: docs/TEST-DESIGN.md. Mô hình: judge/runner/suite_bank.py; phần chung: judge/runner/suite_exam.py.
import time

from njlib import WA, Fail, cases, group, sample, timeout
import suite_bank as B
from suite_exam import ask, check_script, exam_server_suite, hello

INIT = {a: b for a, _, b in B.ACCOUNTS}
PIN = {a: p for a, p, _ in B.ACCOUNTS}


def login(ctx, acc="1001", name=None):
    c = hello(ctx, name or acc)
    ask(c, f"LOGIN {acc} {PIN[acc]}", "200 OK")
    return c


def script(ctx, cmds, **kw):
    return check_script(ctx, B.Model, cmds, **kw)


@sample
def test_example(ctx):
    """Ví dụ trong đề"""
    c = hello(ctx)
    ask(c, "LOGIN 1001 1111", "200 OK")
    ask(c, "BALANCE", "200 OK 5000000")
    ask(c, "TRANSFER 1002 1500000", "200 OK 3500000")
    ask(c, "TRANSFER 1003 9000000", "409 INSUFFICIENT_FUNDS")
    ask(c, "HISTORY", ["200 OK 1", "OUT|1002|1500000"])
    ask(c, "QUIT", "200 OK")
    c.expect_closed()


@sample
def test_each_error_code(ctx):
    """Mỗi mã lỗi một lần"""
    c = hello(ctx)
    ask(c, "BALANCE", "401 NOT_LOGGED_IN")
    ask(c, "HISTORY", "401 NOT_LOGGED_IN")
    ask(c, "TRANSFER 1002 1", "401 NOT_LOGGED_IN")
    ask(c, "LOGIN 1001 9999", "403 INVALID_ACCOUNT")
    ask(c, "HELLO", "400 BAD_REQUEST")
    ask(c, "LOGIN 1005 5555", "200 OK")
    ask(c, "TRANSFER 1009 1", "404 ACCOUNT_NOT_FOUND")
    ask(c, "TRANSFER 1005 1", "409 SAME_ACCOUNT")
    ask(c, "TRANSFER 1001 200001", "409 INSUFFICIENT_FUNDS")
    ask(c, "TRANSFER 1001 0", "400 BAD_REQUEST")


@group("basic")
def test_both_sides_updated(ctx):
    """Chuyển tiền cập nhật số dư và lịch sử của CẢ HAI tài khoản"""
    a, b = login(ctx, "1001"), login(ctx, "1004")
    ask(a, "TRANSFER 1004 700000", "200 OK 4300000")
    ask(b, "BALANCE", "200 OK 700000")
    ask(b, "HISTORY", ["200 OK 1", "IN|1001|700000"])
    ask(b, "TRANSFER 1001 200000", "200 OK 500000")
    ask(a, "BALANCE", "200 OK 4500000")
    ask(a, "HISTORY", ["200 OK 2", "IN|1004|200000", "OUT|1004|700000"])


@group("basic")
def test_history_empty_and_order(ctx):
    """HISTORY rỗng là '200 OK 0'; có giao dịch thì mới nhất trước"""
    script(ctx, ["LOGIN 1003 3333", "HISTORY", "TRANSFER 1001 1", "TRANSFER 1002 2", "TRANSFER 1005 3", "HISTORY",
                 "LOGIN 1005 5555", "HISTORY", "LOGIN 1001 1111", "HISTORY"])


@group("basic")
def test_check_priority(ctx):
    """Thứ tự kiểm tra TRANSFER: 400 → 401 → 404 → 409 SAME_ACCOUNT → 409 INSUFFICIENT_FUNDS"""
    c = hello(ctx)
    ask(c, "TRANSFER 9999 abc", "400 BAD_REQUEST")
    ask(c, "TRANSFER 9999 1", "401 NOT_LOGGED_IN")
    ask(c, "LOGIN 1004 4444", "200 OK")
    ask(c, "TRANSFER 9999 999999999", "404 ACCOUNT_NOT_FOUND")
    ask(c, "TRANSFER 1004 999999999", "409 SAME_ACCOUNT")
    ask(c, "TRANSFER 1004 0", "400 BAD_REQUEST")
    ask(c, "TRANSFER 1001 1", "409 INSUFFICIENT_FUNDS")


@group("basic")
def test_login_state_per_connection(ctx):
    """Trạng thái đăng nhập riêng từng kết nối; LOGIN sai giữ nguyên trạng thái; LOGIN lại để đổi tài khoản"""
    a, b = hello(ctx, "A"), hello(ctx, "B")
    ask(a, "LOGIN 1002 2222", "200 OK")
    ask(b, "BALANCE", "401 NOT_LOGGED_IN")
    ask(a, "LOGIN 1003 0000", "403 INVALID_ACCOUNT")
    ask(a, "BALANCE", "200 OK 3000000")
    ask(a, "LOGIN 1003 3333", "200 OK")
    ask(a, "BALANCE", "200 OK 1000000")
    ask(b, "LOGIN 1002 3333", "403 INVALID_ACCOUNT")
    ask(b, "BALANCE", "401 NOT_LOGGED_IN")


@group("basic")
def test_shared_account(ctx):
    """Hai kết nối cùng một tài khoản thấy cùng số dư và lịch sử"""
    a, b = login(ctx, "1002"), login(ctx, "1002")
    ask(a, "TRANSFER 1003 1000000", "200 OK 2000000")
    ask(b, "TRANSFER 1003 1500000", "200 OK 500000")
    ask(a, "TRANSFER 1003 500001", "409 INSUFFICIENT_FUNDS")
    ask(a, "HISTORY", ["200 OK 2", "OUT|1003|1500000", "OUT|1003|1000000"])
    ask(b, "BALANCE", "200 OK 500000")


@group("basic")
def test_quit(ctx):
    """QUIT: 200 OK rồi đóng, không cần đăng nhập; QUIT thừa tham số là 400"""
    a = hello(ctx)
    ask(a, "QUIT x", "400 BAD_REQUEST")
    ask(a, "QUIT", "200 OK")
    a.expect_closed()


@group("edge")
@cases("1001 1111", "1002 2222", "1003 3333", "1004 4444", "1005 5555", title="LOGIN {0}: hợp lệ")
def test_valid_logins(ctx, cred):
    c = hello(ctx)
    ask(c, f"LOGIN {cred}", "200 OK")
    acc = cred.split()[0]
    ask(c, "BALANCE", f"200 OK {INIT[acc]}")


@group("edge")
@cases("1001 2222", "1001 111", "1001 11111", "1006 1111", "100 1111", "10011 1111", "1001 1111x", "abcd 1111",
       "1001 0000", "0000 0000", title="LOGIN {0}: 403")
def test_invalid_logins(ctx, cred):
    c = hello(ctx)
    ask(c, f"LOGIN {cred}", "403 INVALID_ACCOUNT")
    ask(c, "BALANCE", "401 NOT_LOGGED_IN")


@group("edge")
def test_amount_boundaries(ctx):
    """Số tiền: 0, 1, đúng bằng số dư, số dư + 1, 9 chữ số, 10 chữ số, số 0 đứng đầu, ký tự lạ"""
    script(ctx, ["LOGIN 1005 5555"] + [f"TRANSFER 1001 {a}" for a in
                                       ["0", "00", "-1", "+1", "1x", "1.0", "1e3", "200001", "999999999", "1000000000",
                                        "0000000001", "00000000001", "199999", "1", "0", "1", "1"]]
           + ["BALANCE", "HISTORY"], pipelined=True)


@group("edge")
def test_zero_balance_account(ctx):
    """Tài khoản số dư 0 không chuyển được đồng nào; nhận tiền xong thì chuyển được đúng số đó"""
    script(ctx, ["LOGIN 1004 4444", "TRANSFER 1001 1", "BALANCE", "LOGIN 1001 1111", "TRANSFER 1004 300",
                 "LOGIN 1004 4444", "TRANSFER 1002 301", "TRANSFER 1002 300", "TRANSFER 1002 1", "BALANCE", "HISTORY"])


@group("edge")
def test_history_keeps_last_10(ctx):
    """HISTORY chỉ giữ 10 giao dịch gần nhất (mới nhất trước), kể cả khi vòng lặp bị quay nhiều lần"""
    cmds = ["LOGIN 1001 1111"] + [f"TRANSFER {'1002' if i % 2 else '1003'} {i + 1}" for i in range(27)] + ["HISTORY"]
    cmds += ["LOGIN 1003 3333", "HISTORY", "LOGIN 1002 2222", "HISTORY"]
    script(ctx, cmds, pipelined=True)


@group("edge")
def test_history_counts_in_and_out_together(ctx):
    """Lịch sử chung cho tiền vào và tiền ra, giới hạn 10 tính cả hai"""
    cmds = []
    for i in range(7):
        cmds += ["LOGIN 1001 1111", f"TRANSFER 1002 {i + 10}", "LOGIN 1002 2222", f"TRANSFER 1001 {i + 100}"]
    cmds += ["HISTORY", "LOGIN 1001 1111", "HISTORY"]
    script(ctx, cmds, pipelined=True)


@group("edge")
def test_token_counts_and_case(ctx):
    """Sai số thành phần, sai hoa thường, lệnh lạ: 400"""
    script(ctx, ["LOGIN", "LOGIN 1001", "LOGIN 1001 1111 x", "login 1001 1111", "LOGIN 1001 1111", "BALANCE x", "balance",
                 "HISTORY 5", "history", "TRANSFER", "TRANSFER 1002", "TRANSFER 1002 1 1", "transfer 1002 1",
                 "BALANCEX", "PAY 1002 1", "BALANCE"], pipelined=True)


@group("edge")
def test_account_ids_exact(ctx):
    """Số tài khoản phải khớp cả chuỗi"""
    script(ctx, ["LOGIN 1001 1111"] + [f"TRANSFER {a} 1" for a in ["1002", "1002x", "01002", "100", "10020", "1 002",
                                                                     "1009", "x"]] + ["HISTORY"], pipelined=True)


# ------------------------------ đồng thời ------------------------------

@group("concurrency")
@timeout(15)
def test_race_drain_account(ctx):
    """32 kết nối cùng tài khoản 1005 (200000) cùng chuyển 10000: đúng 20 lệnh thành công, số dư về 0"""
    cs = [login(ctx, "1005", name=f"c{i}") for i in range(32)]
    for c in cs:
        c.send_line("TRANSFER 1001 10000")
    got = [c.recv_line(2) for c in cs]
    ok = [g for g in got if g.startswith("200 OK ")]
    if len(ok) != 20 or any(g not in ok and g != "409 INSUFFICIENT_FUNDS" for g in got):
        raise Fail(WA, f"đúng 20 lệnh phải thành công, thực tế {len(ok)}")
    if sorted(int(g.split()[2]) for g in ok) != list(range(0, 200000, 10000)):
        raise Fail(WA, f"số dư trả về sau mỗi lần chuyển phải là 190000, 180000, …, 0 (mỗi giá trị đúng một lần)")
    ask(cs[0], "BALANCE", "200 OK 0")
    ask(cs[1], "LOGIN 1001 1111", "200 OK")
    ask(cs[1], "BALANCE", "200 OK 5200000")


def run_transfers(ctx, cs, plans, timeout_s=3):
    """Mỗi client dồn các lệnh TRANSFER của mình; trả về {tk: số dư cuối} suy ra từ các lệnh thành công."""
    for c, (me, plan) in zip(cs, plans):
        c.send("".join(f"TRANSFER {to} {amt}\n" for to, amt in plan))
    bal = dict(INIT)
    for c, (me, plan) in zip(cs, plans):
        for to, amt in plan:
            g = c.recv_line(timeout_s)
            if g.startswith("200 OK "):
                bal[me] -= amt
                bal[to] += amt
            elif g != "409 INSUFFICIENT_FUNDS":
                raise Fail(WA, f"{c.name}: TRANSFER {to} {amt} nhận {g!r}")
    return bal


def verify_balances(ctx, cs, bal):
    if sum(bal.values()) != sum(INIT.values()):
        raise Fail(WA, "tổng tiền trong hệ thống thay đổi")
    for a, v in bal.items():
        if v < 0:
            raise Fail(WA, f"tài khoản {a} bị âm ({v}): chuyển quá số dư")
        c = cs[0]
        ask(c, f"LOGIN {a} {PIN[a]}", "200 OK")
        ask(c, "BALANCE", f"200 OK {v}")


@group("concurrency")
@timeout(25)
def test_race_conservation(ctx):
    """32 client (5 tài khoản) dồn 50 lệnh chuyển tiền ngẫu nhiên mỗi người: tổng tiền bảo toàn, không ai âm,
    số dư cuối khớp đúng các lệnh đã báo thành công"""
    rng = ctx.rng
    accs = [a for a, _, _ in B.ACCOUNTS]
    cs, plans = [], []
    for i in range(32):
        me = accs[i % 5]
        cs.append(login(ctx, me, name=f"c{i}"))
        plans.append((me, [(rng.choice([a for a in accs if a != me]), rng.choice([1000, 50000, 120000, 400000, 900000]))
                           for _ in range(50)]))
    bal = run_transfers(ctx, cs, plans)
    verify_balances(ctx, cs, bal)


@group("concurrency")
@timeout(25)
def test_cross_transfers_no_deadlock(ctx):
    """Hai nhóm chuyển ngược chiều nhau cùng lúc (1001→1002 và 1002→1001, 1003↔1005): không treo, không sai số"""
    cs, plans = [], []
    pairs = [("1001", "1002"), ("1002", "1001"), ("1003", "1005"), ("1005", "1003")]
    for i in range(32):
        me, to = pairs[i % 4]
        cs.append(login(ctx, me, name=f"c{i}"))
        plans.append((me, [(to, 1000 + (i % 7))] * 60))
    bal = run_transfers(ctx, cs, plans, timeout_s=5)
    verify_balances(ctx, cs, bal)


# ------------------------------ robust ------------------------------

@group("robust")
def test_rst_keeps_money(ctx):
    """Client mất kết nối đột ngột sau khi chuyển tiền: giao dịch vẫn còn, chỗ được trả lại"""
    a = login(ctx, "1002")
    ask(a, "TRANSFER 1004 123456", "200 OK 2876544")
    a.reset()
    time.sleep(0.2)
    b = login(ctx, "1004")
    ask(b, "BALANCE", "200 OK 123456")
    ask(b, "HISTORY", ["200 OK 1", "IN|1002|123456"])


globals().update(exam_server_suite(
    B.Model, B.random_line, ping=("BALANCE", "401 NOT_LOGGED_IN"), login="LOGIN 1001 1111",
    script=["LOGIN 1001 1111", "BALANCE", "TRANSFER 1002 100", "TRANSFER 1002 9999999", "HISTORY", "TRANSFER 1009 1",
            "HISTORY", "QUIT"],
    garbage=["TRANSFER 10\xe902 1", "TRANSFER 1002 \xff"]))
