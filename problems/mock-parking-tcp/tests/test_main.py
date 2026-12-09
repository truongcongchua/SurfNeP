# Thiết kế: docs/TEST-DESIGN.md. Mô hình: judge/runner/suite_park.py; phần chung: judge/runner/suite_exam.py.
import time

from njlib import WA, Fail, cases, group, sample, timeout
import suite_park as P
from suite_exam import Io, ask, exam_server_suite

IO = Io(greet=None, busy_reply=P.BUSY, ping=P.PING)
hello = IO.hello
NOT_LOGGED = "401 UNAUTHORIZED NOT_LOGGED_IN"
ALL_FREE = P.list_line({})


def login(ctx, user="user01", name=None):
    c = hello(ctx, name or user)
    ask(c, f"LOGIN {user} {P.PASSWORD}", "200 OK")
    return c


def script(ctx, cmds, **kw):
    return IO.check_script(ctx, P.Model, cmds, **kw)


def occupied(*slots):
    return P.list_line({s: "x" for s in slots})


@sample
def test_example(ctx):
    """Ví dụ trong đề"""
    c = hello(ctx)
    ask(c, "LOGIN user01 123456", "200 OK")
    ask(c, "PARK 5", "200 OK 5")
    ask(c, "LIST", occupied(5))
    ask(c, "MY_SLOT", "200 OK 5")
    ask(c, "LEAVE 5", "200 OK 5")
    ask(c, "MY_SLOT", "200 OK NONE")
    ask(c, "QUIT", "200 OK")
    c.expect_closed()


@sample
def test_each_error_code(ctx):
    """Mỗi mã lỗi một lần"""
    a = hello(ctx, "A")
    ask(a, "HELLO", "400 BAD_REQUEST")
    ask(a, "PARK 5", NOT_LOGGED)
    ask(a, "LOGIN user01 sai", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(a, "LOGIN user01 123456", "200 OK")
    ask(a, "LOGIN user02 123456", "409 CONFLICT ALREADY_LOGGED_IN")
    b = hello(ctx, "B")
    ask(b, "LOGIN user01 123456", "409 CONFLICT ACCOUNT_IN_USE")
    ask(b, "LOGIN user02 123456", "200 OK")
    ask(a, "PARK 5", "200 OK 5")
    ask(a, "PARK 6", "409 CONFLICT ALREADY_PARKED")
    ask(b, "PARK 5", "409 CONFLICT SLOT_OCCUPIED")
    ask(b, "LEAVE 7", "409 CONFLICT SLOT_FREE")
    ask(b, "LEAVE 5", "409 CONFLICT NOT_YOUR_SLOT")


@group("basic")
def test_silent_until_first_command(ctx):
    """Server không gửi gì khi client mới kết nối (không có lời chào)"""
    c = ctx.connect(name="im lang")
    c.expect_silence(0.4)
    ask(c, "LIST", NOT_LOGGED)


@group("basic")
def test_park_leave_flow(ctx):
    """PARK / LIST / MY_SLOT / LEAVE cập nhật đúng; LIST là một dòng đủ 20 phần tử"""
    c = login(ctx)
    ask(c, "LIST", ALL_FREE)
    ask(c, "MY_SLOT", "200 OK NONE")
    ask(c, "PARK 20", "200 OK 20")
    ask(c, "LIST", occupied(20))
    ask(c, "MY_SLOT", "200 OK 20")
    ask(c, "LEAVE 20", "200 OK 20")
    ask(c, "LIST", ALL_FREE)
    ask(c, "PARK 1", "200 OK 1")
    ask(c, "LIST", occupied(1))
    ask(c, "LEAVE 1", "200 OK 1")
    ask(c, "MY_SLOT", "200 OK NONE")


@group("basic")
def test_list_is_shared(ctx):
    """Vị trí do client này chiếm hiện ra trong LIST của client khác"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "PARK 3", "200 OK 3")
    ask(b, "PARK 12", "200 OK 12")
    ask(a, "LIST", occupied(3, 12))
    ask(b, "LIST", occupied(3, 12))
    ask(a, "MY_SLOT", "200 OK 3")
    ask(b, "MY_SLOT", "200 OK 12")
    ask(a, "LEAVE 3", "200 OK 3")
    ask(b, "LIST", occupied(12))


@group("basic")
def test_one_slot_per_account(ctx):
    """Mỗi tài khoản chỉ chiếm một vị trí: PARK lần hai (cùng hay khác vị trí) là ALREADY_PARKED; LEAVE xong thì PARK lại được"""
    c = login(ctx)
    ask(c, "PARK 4", "200 OK 4")
    ask(c, "PARK 4", "409 CONFLICT ALREADY_PARKED")
    ask(c, "PARK 9", "409 CONFLICT ALREADY_PARKED")
    ask(c, "LIST", occupied(4))
    ask(c, "LEAVE 4", "200 OK 4")
    ask(c, "PARK 9", "200 OK 9")
    ask(c, "LIST", occupied(9))


@group("basic")
def test_leave_only_own_slot(ctx):
    """LEAVE: vị trí trống -> SLOT_FREE; của người khác -> NOT_YOUR_SLOT và không bị giải phóng; của mình -> OK"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "PARK 8", "200 OK 8")
    ask(b, "LEAVE 8", "409 CONFLICT NOT_YOUR_SLOT")
    ask(b, "LEAVE 9", "409 CONFLICT SLOT_FREE")
    ask(b, "LIST", occupied(8))
    ask(b, "PARK 8", "409 CONFLICT SLOT_OCCUPIED")
    ask(a, "LEAVE 8", "200 OK 8")
    ask(a, "LEAVE 8", "409 CONFLICT SLOT_FREE")
    ask(b, "PARK 8", "200 OK 8")
    ask(a, "LEAVE 8", "409 CONFLICT NOT_YOUR_SLOT")
    ask(b, "MY_SLOT", "200 OK 8")


@group("basic")
def test_login_rules(ctx):
    """LOGIN: sai thông tin -> 401; kết nối đã đăng nhập -> ALREADY_LOGGED_IN; tài khoản đang dùng nơi khác -> ACCOUNT_IN_USE"""
    a, b = hello(ctx, "A"), hello(ctx, "B")
    ask(a, "LOGIN user05 123456", "200 OK")
    ask(a, "LOGIN user05 123456", "409 CONFLICT ALREADY_LOGGED_IN")
    ask(a, "LOGIN user06 123456", "409 CONFLICT ALREADY_LOGGED_IN")
    ask(a, "LOGIN user06 000000", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(b, "LOGIN user05 123456", "409 CONFLICT ACCOUNT_IN_USE")
    ask(b, "LOGIN user05 654321", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(b, "LIST", NOT_LOGGED)
    ask(b, "LOGIN user06 123456", "200 OK")
    ask(a, "MY_SLOT", "200 OK NONE")  # A vẫn là user05, không bị đổi tài khoản


@group("basic")
def test_account_free_after_quit(ctx):
    """QUIT trả tài khoản: kết nối khác đăng nhập được ngay"""
    a, b = login(ctx, "user07"), hello(ctx, "B")
    ask(b, "LOGIN user07 123456", "409 CONFLICT ACCOUNT_IN_USE")
    ask(a, "QUIT", "200 OK")
    a.expect_closed()
    time.sleep(0.1)
    ask(b, "LOGIN user07 123456", "200 OK")


@group("basic")
def test_quit_releases_slot(ctx):
    """QUIT trả vị trí đang chiếm; không cần LEAVE trước"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "PARK 11", "200 OK 11")
    ask(b, "PARK 11", "409 CONFLICT SLOT_OCCUPIED")
    ask(a, "QUIT", "200 OK")
    a.expect_closed()
    time.sleep(0.1)
    ask(b, "LIST", ALL_FREE)
    ask(b, "PARK 11", "200 OK 11")


@group("basic")
def test_quit(ctx):
    """QUIT: 200 OK rồi đóng, không cần đăng nhập; QUIT thừa tham số là 400"""
    a = hello(ctx)
    ask(a, "QUIT x", "400 BAD_REQUEST")
    ask(a, "QUIT", "200 OK")
    a.expect_closed()


@group("basic")
def test_check_priority(ctx):
    """Thứ tự kiểm tra: 400 trước 401 trước 409; ALREADY_PARKED trước SLOT_OCCUPIED; SLOT_FREE trước NOT_YOUR_SLOT"""
    a, b = hello(ctx, "A"), hello(ctx, "B")
    ask(a, "PARK x", "400 BAD_REQUEST")
    ask(a, "PARK 5", NOT_LOGGED)
    ask(a, "LEAVE 21", "400 BAD_REQUEST")
    ask(a, "LEAVE 5", NOT_LOGGED)
    ask(a, "LIST x", "400 BAD_REQUEST")
    ask(a, "MY_SLOT x", "400 BAD_REQUEST")
    ask(a, "LOGIN user01 sai", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(a, "LOGIN user01 123456", "200 OK")
    ask(b, "LOGIN user02 123456", "200 OK")
    ask(b, "PARK 7", "200 OK 7")
    ask(a, "PARK 5", "200 OK 5")
    ask(a, "PARK 7", "409 CONFLICT ALREADY_PARKED")   # đã có chỗ: ALREADY_PARKED thắng SLOT_OCCUPIED
    ask(b, "PARK 5", "409 CONFLICT ALREADY_PARKED")
    ask(b, "LEAVE 7", "200 OK 7")
    ask(b, "PARK 5", "409 CONFLICT SLOT_OCCUPIED")
    ask(b, "LEAVE 6", "409 CONFLICT SLOT_FREE")
    ask(b, "LEAVE 5", "409 CONFLICT NOT_YOUR_SLOT")


@group("basic")
def test_all_twenty_slots(ctx):
    """20 tài khoản chiếm đủ 20 vị trí; người thứ 21 không chiếm được vị trí nào; trả hết thì trống"""
    cs = [login(ctx, f"user{i:02d}") for i in range(1, 21)]
    for i, c in enumerate(cs, 1):
        ask(c, f"PARK {i}", f"200 OK {i}")
    extra = login(ctx, "user21")
    ask(extra, "LIST", P.list_line({i: "x" for i in range(1, 21)}))
    for s in (1, 7, 20):
        ask(extra, f"PARK {s}", "409 CONFLICT SLOT_OCCUPIED")
        ask(extra, f"LEAVE {s}", "409 CONFLICT NOT_YOUR_SLOT")
    ask(cs[6], "LEAVE 7", "200 OK 7")
    ask(extra, "PARK 7", "200 OK 7")
    for i, c in enumerate(cs, 1):
        if i != 7:
            ask(c, f"LEAVE {i}", f"200 OK {i}")
    ask(extra, "LIST", occupied(7))


# ------------------------------ biên ------------------------------

@group("edge")
@cases("user01", "user09", "user10", "user19", "user32", title="LOGIN {0}: hợp lệ")
def test_valid_users(ctx, user):
    c = hello(ctx)
    ask(c, f"LOGIN {user} 123456", "200 OK")
    ask(c, "MY_SLOT", "200 OK NONE")


@group("edge")
@cases("user00 123456", "user33 123456", "user1 123456", "user001 123456", "User01 123456", "USER01 123456",
       "user01x 123456", "xuser01 123456", "admin 123456", "user01 12345", "user01 1234567", "user01 123456x",
       "user01 000000", "user01 password", "user0a 123456", "user-1 123456", title="LOGIN {0}: 401")
def test_invalid_logins(ctx, cred):
    c = hello(ctx)
    ask(c, f"LOGIN {cred}", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(c, "LIST", NOT_LOGGED)


@group("edge")
@cases("1", "5", "05", "005", "10", "010", "20", "020", "001", title="PARK {0}: hợp lệ")
def test_valid_slots(ctx, tok):
    c = login(ctx)
    n = int(tok)
    ask(c, f"PARK {tok}", f"200 OK {n}")
    ask(c, "MY_SLOT", f"200 OK {n}")
    ask(c, f"LEAVE {tok.zfill(3)}", f"200 OK {n}")


@group("edge")
@cases("0", "00", "000", "21", "30", "99", "100", "1000", "0001", "-1", "+5", "5x", "x5", "x", "1.0", "0x5", "5,",
       title="PARK/LEAVE {0}: 400")
def test_invalid_slots(ctx, tok):
    c = login(ctx)
    ask(c, f"PARK {tok}", "400 BAD_REQUEST")
    ask(c, f"LEAVE {tok}", "400 BAD_REQUEST")
    ask(c, "LIST", ALL_FREE)
    ask(c, "MY_SLOT", "200 OK NONE")


@group("edge")
def test_token_counts_and_case(ctx):
    """Sai số thành phần, sai hoa thường, lệnh lạ: 400"""
    script(ctx, ["LOGIN", "LOGIN user01", "LOGIN user01 123456 x", "login user01 123456", "LOGIN user01 123456", "LIST x",
                 "list", "MY_SLOT 1", "my_slot", "MYSLOT", "MY SLOT", "PARK", "PARK 1 2", "park 1", "LEAVE", "LEAVE 1 2",
                 "leave 1", "LISTX", "PARKING 5", "QUIT now", "LIST", "MY_SLOT"], pipelined=True)


@group("edge")
def test_blank_and_garbage_lines(ctx):
    """Dòng trống và dòng rác khi chưa/đã đăng nhập: 400"""
    script(ctx, ["", " ", "\t", "LIST\t", "LOGIN user01 123456", "", "PARK  5", "PARK 5 ", " PARK 5", "PARK 5"],
           pipelined=True)


@group("edge")
def test_long_line(ctx):
    """Dòng rất dài (900 byte) là 400 và không làm hỏng các lệnh sau"""
    c = login(ctx)
    ask(c, "PARK " + "9" * 900, "400 BAD_REQUEST")
    ask(c, "LOGIN " + "u" * 900 + " 123456", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(c, "PARK 3", "200 OK 3")


@group("edge")
def test_long_line_in_pieces(ctx):
    """Lệnh dài ~900 byte đến thành nhiều mảnh cách nhau: ghép đúng rồi mới trả lời"""
    c = login(ctx)
    line = "PARK " + "0" * 800 + "9"
    c.send(line[:300])
    time.sleep(0.15)
    c.send(line[300:700])
    time.sleep(0.15)
    c.expect_silence(0.1)
    c.send(line[700:] + chr(10))
    c.expect_line("400 BAD_REQUEST")
    long_login = "LOGIN " + "u" * 880 + " 123456"
    c.send(long_login[:500])
    time.sleep(0.1)
    c.send(long_login[500:] + chr(10))
    c.expect_line("401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(c, "PARK 2", "200 OK 2")


@group("edge")
def test_failed_commands_change_nothing(ctx):
    """Lệnh lỗi không đổi dữ liệu"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "PARK 5", "200 OK 5")
    for cmd, rep in [("PARK 5", "409 CONFLICT SLOT_OCCUPIED"), ("PARK 0", "400 BAD_REQUEST"),
                     ("LEAVE 5", "409 CONFLICT NOT_YOUR_SLOT"), ("LEAVE 6", "409 CONFLICT SLOT_FREE")]:
        ask(b, cmd, rep)
    ask(hello(ctx, "C"), "LOGIN user01 123456", "409 CONFLICT ACCOUNT_IN_USE")
    ask(b, "LIST", occupied(5))
    ask(b, "MY_SLOT", "200 OK NONE")
    ask(a, "PARK 6", "409 CONFLICT ALREADY_PARKED")
    ask(a, "MY_SLOT", "200 OK 5")
    ask(a, "LIST", occupied(5))


# ------------------------------ giải phóng khi mất kết nối ------------------------------

@group("robust")
def test_reset_releases_account_and_slot(ctx):
    """Mất kết nối đột ngột (RST): tài khoản và vị trí được trả; đăng nhập lại và chiếm lại đúng vị trí đó"""
    a = login(ctx, "user01")
    ask(a, "PARK 5", "200 OK 5")
    a.reset()
    time.sleep(0.25)
    b = login(ctx, "user01")
    ask(b, "MY_SLOT", "200 OK NONE")
    ask(b, "LIST", ALL_FREE)
    ask(b, "PARK 5", "200 OK 5")


@group("robust")
def test_close_releases_account_and_slot(ctx):
    """Client đóng kết nối (FIN) mà không QUIT: giải phóng cả tài khoản lẫn vị trí cho người khác"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "PARK 15", "200 OK 15")
    ask(b, "PARK 15", "409 CONFLICT SLOT_OCCUPIED")
    a.close()
    time.sleep(0.25)
    ask(b, "PARK 15", "200 OK 15")
    c = login(ctx, "user01")
    ask(c, "LIST", occupied(15))
    ask(c, "MY_SLOT", "200 OK NONE")


@group("robust")
def test_half_close_releases_after_replies(ctx):
    """Client gửi PARK rồi đóng chiều gửi: vẫn nhận phản hồi, sau đó server đóng và giải phóng"""
    a = login(ctx, "user01")
    a.send("PARK 2\nMY_SLOT\n")
    a.shutdown_write()
    a.expect_line("200 OK 2")
    a.expect_line("200 OK 2")
    a.expect_closed()
    time.sleep(0.2)
    b = login(ctx, "user02")
    ask(b, "LIST", ALL_FREE)


@group("robust")
def test_new_connection_not_logged_in_after_reuse(ctx):
    """Kết nối mới nhận lại chỗ của kết nối cũ không thừa hưởng đăng nhập hay vị trí"""
    for k in range(3):
        a = login(ctx, "user01", f"cu{k}")
        ask(a, "PARK 4", "200 OK 4")
        a.reset() if k % 2 else a.close()
        time.sleep(0.2)
        b = hello(ctx, f"moi{k}")
        ask(b, "MY_SLOT", NOT_LOGGED)
        ask(b, "PARK 5", NOT_LOGGED)
        b.close()
        time.sleep(0.1)


@group("robust")
@timeout(15)
def test_account_churn(ctx):
    """60 lượt: đăng nhập user01, chiếm vị trí, rồi rời đi (QUIT / close / RST xen kẽ): trạng thái luôn sạch"""
    for i in range(60):
        c = login(ctx, "user01", f"c{i}")
        ask(c, "MY_SLOT", "200 OK NONE")
        ask(c, f"PARK {1 + i % 20}", f"200 OK {1 + i % 20}")
        if i % 3 == 0:
            ask(c, "QUIT", "200 OK")
            c.expect_closed()
        elif i % 3 == 1:
            c.close()
        else:
            c.reset()
        if i % 10 == 9:
            time.sleep(0.15)
        else:
            time.sleep(0.06)
    d = login(ctx, "user01", "cuoi")
    ask(d, "LIST", ALL_FREE)


# ------------------------------ đồng thời ------------------------------

def send_all(cs, cmd):
    for c in cs:
        c.send_line(cmd)


@group("concurrency")
@timeout(20)
def test_race_same_slot(ctx):
    """32 client cùng PARK một vị trí: đúng một client thành công, 31 client nhận SLOT_OCCUPIED (3 vòng, vị trí khác nhau)"""
    cs = [login(ctx, f"user{i:02d}", f"c{i}") for i in range(1, 33)]
    for rnd, slot in enumerate((7, 1, 20)):
        send_all(cs, f"PARK {slot}")
        got = [c.recv_line(2) for c in cs]
        win = [i for i, g in enumerate(got) if g == f"200 OK {slot}"]
        if len(win) != 1 or any(g != f"200 OK {slot}" and g != "409 CONFLICT SLOT_OCCUPIED" for g in got):
            raise Fail(WA, f"vòng {rnd}: PARK {slot} phải thành công đúng một lần, nhận {sorted(set(got))} "
                           f"({len(win)} thành công)")
        for i, c in enumerate(cs):
            ask(c, "MY_SLOT", f"200 OK {slot}" if i == win[0] else "200 OK NONE")
        ask(cs[win[0]], f"LEAVE {slot}", f"200 OK {slot}")
        ask(cs[0], "LIST", ALL_FREE)


@group("concurrency")
@timeout(20)
def test_race_same_account_login(ctx):
    """32 kết nối cùng LOGIN một tài khoản: đúng một kết nối thành công, 31 kết nối nhận ACCOUNT_IN_USE"""
    for user in ("user05", "user32"):
        cs = [hello(ctx, f"c{i}") for i in range(32)]
        send_all(cs, f"LOGIN {user} 123456")
        got = [c.recv_line(2) for c in cs]
        ok = [i for i, g in enumerate(got) if g == "200 OK"]
        if len(ok) != 1 or any(g not in ("200 OK", "409 CONFLICT ACCOUNT_IN_USE") for g in got):
            raise Fail(WA, f"LOGIN {user} đồng thời phải thành công đúng một lần, nhận {sorted(set(got))} "
                           f"({len(ok)} thành công)")
        ask(cs[ok[0]], "QUIT", "200 OK")
        for c in cs:
            c.close()
        time.sleep(0.2)


@group("concurrency")
@timeout(20)
def test_race_many_slots(ctx):
    """32 client chọn ngẫu nhiên trong 12 vị trí: mỗi vị trí có người xin đều có đúng một người thắng; LIST và MY_SLOT khớp"""
    rng = ctx.rng
    cs = [login(ctx, f"user{i:02d}", f"c{i}") for i in range(1, 33)]
    want = [rng.randint(1, 12) for _ in cs]
    for c, s in zip(cs, want):
        c.send_line(f"PARK {s}")
    got = [c.recv_line(2) for c in cs]
    winners = {}
    for i, (s, g) in enumerate(zip(want, got)):
        if g == f"200 OK {s}":
            if s in winners:
                raise Fail(WA, f"vị trí {s} được trao cho hai client")
            winners[s] = i
        elif g != "409 CONFLICT SLOT_OCCUPIED":
            raise Fail(WA, f"c{i + 1}: PARK {s} nhận {g!r}")
    if set(winners) != set(want):
        raise Fail(WA, f"vị trí {sorted(set(want) - set(winners))} có người xin nhưng không ai được")
    ask(cs[0], "LIST", P.list_line(winners))
    for s, i in winners.items():
        ask(cs[i], "MY_SLOT", f"200 OK {s}")
    for i, c in enumerate(cs):
        if i not in winners.values():
            ask(c, "MY_SLOT", "200 OK NONE")


@group("concurrency")
@timeout(25)
def test_race_park_leave_cycle(ctx):
    """32 client cùng PARK 3 / LEAVE 3 liên tục (dồn lệnh): chỉ người đang giữ mới LEAVE thành công, cuối cùng bãi trống"""
    cs = [login(ctx, f"user{i:02d}", f"c{i}") for i in range(1, 33)]
    rounds = 40
    for c in cs:
        c.send("PARK 3\nLEAVE 3\n" * rounds)
    total_ok = 0
    for c in cs:
        for r in range(rounds):
            p, l = c.recv_line(4), c.recv_line(4)
            if p == "200 OK 3":
                total_ok += 1
                if l != "200 OK 3":
                    raise Fail(WA, f"{c.name}: giữ vị trí 3 mà LEAVE 3 nhận {l!r}")
            elif p == "409 CONFLICT SLOT_OCCUPIED":
                if l not in ("409 CONFLICT NOT_YOUR_SLOT", "409 CONFLICT SLOT_FREE"):
                    raise Fail(WA, f"{c.name}: không giữ vị trí 3 mà LEAVE 3 nhận {l!r}")
            else:
                raise Fail(WA, f"{c.name}: PARK 3 nhận {p!r}")
    if total_ok < rounds:
        raise Fail(WA, f"chỉ {total_ok} lượt PARK thành công, quá ít")
    ask(cs[0], "LIST", ALL_FREE)
    ask(cs[1], "PARK 3", "200 OK 3")


@group("concurrency")
@timeout(25)
def test_random_workers_invariants(ctx):
    """32 client dồn ngẫu nhiên PARK/LEAVE/LIST/MY_SLOT trên 6 vị trí: không vị trí nào có hai chủ; MY_SLOT cuối khớp LIST"""
    rng = ctx.rng
    cs = [login(ctx, f"user{i:02d}", f"c{i}") for i in range(1, 33)]
    plans = []
    for c in cs:
        plan = [rng.choice([f"PARK {rng.randint(1, 6)}", f"LEAVE {rng.randint(1, 6)}", "LIST", "MY_SLOT"]) for _ in range(60)]
        plans.append(plan)
        c.send("".join(x + "\n" for x in plan))
    for c, plan in zip(cs, plans):
        for cmd in plan:
            g = c.recv_line(4)
            if cmd.startswith("PARK") and g not in (f"200 OK {cmd.split()[1]}", "409 CONFLICT SLOT_OCCUPIED",
                                                      "409 CONFLICT ALREADY_PARKED"):
                raise Fail(WA, f"{c.name}: {cmd} nhận {g!r}")
            if cmd.startswith("LEAVE") and g not in (f"200 OK {cmd.split()[1]}", "409 CONFLICT SLOT_FREE",
                                                       "409 CONFLICT NOT_YOUR_SLOT"):
                raise Fail(WA, f"{c.name}: {cmd} nhận {g!r}")
    mine = {}
    for i, c in enumerate(cs):
        c.send_line("MY_SLOT")
        g = c.recv_line(2)
        if g != "200 OK NONE":
            s = int(g.split()[2])
            if s in mine:
                raise Fail(WA, f"vị trí {s} có hai chủ")
            mine[s] = i
    ask(cs[0], "LIST", P.list_line(mine))


globals().update(exam_server_suite(
    P.Model, P.random_line, ping=P.PING, login="LOGIN user01 123456", login2="LOGIN user02 123456", io=IO,
    script=["LOGIN user01 123456", "LIST", "PARK 5", "LIST", "MY_SLOT", "PARK 6", "LEAVE 7", "LEAVE 5", "MY_SLOT",
            "LOGIN user02 123456", "PARK 05", "LEAVE 5", "QUIT"],
    garbage=["PARK 5\xe9", "LEAVE \xff"]))
