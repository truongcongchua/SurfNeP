# Thiết kế: docs/TEST-DESIGN.md. Mô hình: judge/runner/suite_hold.py; phần chung: judge/runner/suite_exam.py.
# Mặc định chạy server với T = 3600 (không có gì hết hạn giữa chừng); các test về thời gian dùng T = 2 (hoặc 3).
import time

from njlib import WA, Fail, args, cases, group, sample, timeout
import suite_hold as H
from suite_exam import Io, ask, exam_server_suite

IO = Io(greet=None, busy_reply=H.BUSY, ping=H.PING)
hello = IO.hello
NOT_LOGGED = H.NOT_LOGGED
T2 = args("{port}", "2")
T3 = args("{port}", "3")
ALL_VN = H.ALL_VN101
ALL_VJ = H.ALL_VJ202


def login(ctx, user="user01", name=None):
    c = hello(ctx, name or user)
    ask(c, f"LOGIN {user} {H.PASSWORD}", "200 OK")
    return c


def script(ctx, cmds, **kw):
    return IO.check_script(ctx, H.Model, cmds, **kw)


def seats_without(flight, *taken):
    free = [s for s in H.FLIGHTS[flight] if s not in taken]
    return "200 OK " + (",".join(free) if free else "NONE")


@sample
def test_example(ctx):
    """Ví dụ trong đề: hai khách tranh ghế, một người trả tiền, người kia nhả ghế"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "SEATS VJ202", ALL_VJ)
    ask(a, "HOLD VJ202 1A,1B", "200 OK H1")
    ask(b, "HOLD VJ202 1B", "409 CONFLICT SEAT_UNAVAILABLE")
    ask(b, "HOLD VJ202 2A", "200 OK H2")
    ask(a, "SEATS VJ202", seats_without("VJ202", "1A", "1B", "2A"))
    ask(a, "PAY H1", "200 OK H1 PAID")
    ask(a, "MYHOLDS", "200 OK H1:PAID")
    ask(b, "MYHOLDS", "200 OK H2:HELD")
    ask(a, "PAY H1", "409 CONFLICT ALREADY_PAID")
    ask(b, "RELEASE H2", "200 OK H2")
    ask(b, "PAY H2", "409 CONFLICT HOLD_NOT_FOUND")
    ask(b, "SEATS VJ202", seats_without("VJ202", "1A", "1B"))
    ask(a, "QUIT", "200 OK")
    a.expect_closed()


@sample
def test_each_error_code(ctx):
    """Mỗi mã lỗi một lần (trừ HOLD_EXPIRED: xem các test thời gian)"""
    a, b = hello(ctx, "A"), hello(ctx, "B")
    ask(a, "HELLO", "400 BAD_REQUEST")
    ask(a, "SEATS VN101", NOT_LOGGED)
    ask(a, "LOGIN user01 sai", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(a, "LOGIN user01 123456", "200 OK")
    ask(a, "LOGIN user02 123456", "409 CONFLICT ALREADY_LOGGED_IN")
    ask(b, "LOGIN user01 123456", "409 CONFLICT ACCOUNT_IN_USE")
    ask(b, "LOGIN user02 123456", "200 OK")
    ask(a, "SEATS XX999", "409 CONFLICT FLIGHT_NOT_FOUND")
    ask(a, "HOLD VN101 9Z", "409 CONFLICT SEAT_NOT_FOUND")
    ask(a, "HOLD VN101 1A", "200 OK H1")
    ask(a, "HOLD VN101 1B", "200 OK H2")
    ask(a, "HOLD VN101 1C", "409 CONFLICT TOO_MANY_HOLDS")
    ask(b, "HOLD VN101 1A", "409 CONFLICT SEAT_UNAVAILABLE")
    ask(b, "PAY H1", "409 CONFLICT HOLD_NOT_FOUND")
    ask(a, "PAY H1", "200 OK H1 PAID")
    ask(a, "RELEASE H1", "409 CONFLICT ALREADY_PAID")


@group("basic")
def test_silent_until_first_command(ctx):
    """Server không gửi gì khi client mới kết nối (không có lời chào)"""
    c = ctx.connect(name="im lang")
    c.expect_silence(0.4)
    ask(c, "SEATS VN101", NOT_LOGGED)


@group("basic")
def test_hold_and_seats_flow(ctx):
    """SEATS liệt kê ghế còn sẵn theo thứ tự; HOLD cấp mã H1, H2…; MYHOLDS liệt kê lượt giữ của mình"""
    c = login(ctx)
    ask(c, "SEATS VN101", ALL_VN)
    ask(c, "SEATS VJ202", ALL_VJ)
    ask(c, "MYHOLDS", "200 OK NONE")
    ask(c, "HOLD VN101 2B", "200 OK H1")
    ask(c, "SEATS VN101", seats_without("VN101", "2B"))
    ask(c, "HOLD VN101 3C,1A", "200 OK H2")
    ask(c, "SEATS VN101", seats_without("VN101", "2B", "3C", "1A"))
    ask(c, "MYHOLDS", "200 OK H1:HELD,H2:HELD")


@group("basic")
def test_shared_view_and_ids_global(ctx):
    """Ghế bị giữ hiện ra với mọi khách; mã lượt giữ đánh số chung; MYHOLDS chỉ hiện của mình"""
    a, b, c = login(ctx, "user01"), login(ctx, "user02"), login(ctx, "user03")
    ask(a, "HOLD VN101 1A", "200 OK H1")
    ask(b, "HOLD VN101 1B", "200 OK H2")
    ask(c, "HOLD VN101 1C", "200 OK H3")
    ask(a, "HOLD VN101 2A", "200 OK H4")
    for x in (a, b, c):
        ask(x, "SEATS VN101", seats_without("VN101", "1A", "1B", "1C", "2A"))
    ask(a, "MYHOLDS", "200 OK H1:HELD,H4:HELD")
    ask(b, "MYHOLDS", "200 OK H2:HELD")
    ask(c, "MYHOLDS", "200 OK H3:HELD")


@group("basic")
def test_pay_and_release(ctx):
    """PAY giữ ghế vĩnh viễn; RELEASE nhả ghế ngay và làm lượt giữ biến mất"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "HOLD VN101 1A,1B", "200 OK H1")
    ask(a, "HOLD VN101 2A", "200 OK H2")
    ask(a, "PAY H1", "200 OK H1 PAID")
    ask(a, "RELEASE H2", "200 OK H2")
    ask(b, "SEATS VN101", seats_without("VN101", "1A", "1B"))
    ask(a, "MYHOLDS", "200 OK H1:PAID")
    ask(a, "RELEASE H2", "409 CONFLICT HOLD_NOT_FOUND")
    ask(a, "PAY H2", "409 CONFLICT HOLD_NOT_FOUND")
    ask(b, "HOLD VN101 2A", "200 OK H3")
    ask(b, "HOLD VN101 1A", "409 CONFLICT SEAT_UNAVAILABLE")
    ask(a, "PAY H1", "409 CONFLICT ALREADY_PAID")
    ask(a, "RELEASE H1", "409 CONFLICT ALREADY_PAID")
    ask(b, "SEATS VN101", seats_without("VN101", "1A", "1B", "2A"))


@group("basic")
def test_hold_is_all_or_nothing(ctx):
    """HOLD nhiều ghế mà một ghế đã bị giữ: không giữ ghế nào, không tốn lượt, không tăng mã"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "HOLD VN101 2A", "200 OK H1")
    ask(b, "HOLD VN101 1A,2A,3A", "409 CONFLICT SEAT_UNAVAILABLE")
    ask(b, "SEATS VN101", seats_without("VN101", "2A"))
    ask(b, "MYHOLDS", "200 OK NONE")
    ask(b, "HOLD VN101 1A,3A", "200 OK H2")
    ask(b, "HOLD VN101 2B", "200 OK H3")
    ask(b, "SEATS VN101", seats_without("VN101", "2A", "1A", "3A", "2B"))


@group("basic")
def test_two_pending_limit(ctx):
    """Tối đa 2 lượt HELD cùng lúc; PAY hoặc RELEASE một lượt thì giữ thêm được; lượt PAID không tính"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "HOLD VN101 1A", "200 OK H1")
    ask(a, "HOLD VN101 1B", "200 OK H2")
    ask(a, "HOLD VN101 1C", "409 CONFLICT TOO_MANY_HOLDS")
    ask(a, "PAY H1", "200 OK H1 PAID")
    ask(a, "HOLD VN101 1C", "200 OK H3")
    ask(a, "HOLD VN101 2A", "409 CONFLICT TOO_MANY_HOLDS")
    ask(a, "RELEASE H2", "200 OK H2")
    ask(a, "HOLD VN101 2A", "200 OK H4")
    ask(a, "MYHOLDS", "200 OK H1:PAID,H3:HELD,H4:HELD")
    ask(b, "HOLD VN101 3A", "200 OK H5")  # giới hạn tính riêng từng khách


@group("basic")
def test_flights_are_independent(ctx):
    """Cùng tên ghế trên hai chuyến là hai ghế khác nhau"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "HOLD VN101 1A", "200 OK H1")
    ask(b, "HOLD VJ202 1A", "200 OK H2")
    ask(b, "SEATS VJ202", seats_without("VJ202", "1A"))
    ask(b, "SEATS VN101", seats_without("VN101", "1A"))
    ask(b, "HOLD VN101 1A", "409 CONFLICT SEAT_UNAVAILABLE")
    ask(a, "HOLD VJ202 1A", "409 CONFLICT SEAT_UNAVAILABLE")


@group("basic")
def test_seats_none_when_all_taken(ctx):
    """Hết ghế: SEATS trả NONE"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "HOLD VJ202 1A,1B", "200 OK H1")
    ask(b, "HOLD VJ202 2A,2B", "200 OK H2")
    ask(a, "SEATS VJ202", "200 OK NONE")
    ask(a, "RELEASE H1", "200 OK H1")
    ask(b, "SEATS VJ202", "200 OK 1A,1B")


@group("basic")
def test_other_users_hold_not_found(ctx):
    """PAY / RELEASE lượt giữ của người khác hoặc chưa tồn tại: HOLD_NOT_FOUND, không đổi gì"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "HOLD VN101 1A", "200 OK H1")
    ask(b, "PAY H1", "409 CONFLICT HOLD_NOT_FOUND")
    ask(b, "RELEASE H1", "409 CONFLICT HOLD_NOT_FOUND")
    ask(b, "PAY H2", "409 CONFLICT HOLD_NOT_FOUND")
    ask(a, "PAY H2", "409 CONFLICT HOLD_NOT_FOUND")
    ask(a, "MYHOLDS", "200 OK H1:HELD")
    ask(a, "PAY H1", "200 OK H1 PAID")


@group("basic")
def test_check_priority(ctx):
    """Thứ tự: 400 -> 401 -> FLIGHT_NOT_FOUND -> SEAT_NOT_FOUND -> TOO_MANY_HOLDS -> SEAT_UNAVAILABLE"""
    a, b, anon = login(ctx, "user01"), login(ctx, "user02"), hello(ctx, "anon")
    ask(anon, "HOLD VN101 9z", "400 BAD_REQUEST")
    ask(anon, "HOLD VN101 1A", NOT_LOGGED)
    ask(anon, "PAY H0", "400 BAD_REQUEST")
    ask(anon, "PAY H1", NOT_LOGGED)
    ask(anon, "MYHOLDS", NOT_LOGGED)
    ask(a, "HOLD XX999 9Z", "409 CONFLICT FLIGHT_NOT_FOUND")
    ask(a, "HOLD VJ202 3A", "409 CONFLICT SEAT_NOT_FOUND")
    ask(a, "HOLD VN101 1A,9Z", "409 CONFLICT SEAT_NOT_FOUND")
    ask(b, "HOLD VN101 1A", "200 OK H1")
    ask(a, "HOLD VN101 1B", "200 OK H2")
    ask(a, "HOLD VN101 1C", "200 OK H3")
    ask(a, "HOLD VN101 1A", "409 CONFLICT TOO_MANY_HOLDS")  # quá 2 lượt thắng ghế đã có người
    ask(a, "HOLD VN101 9Z", "409 CONFLICT SEAT_NOT_FOUND")  # ghế không tồn tại thắng quá 2 lượt
    ask(b, "HOLD VN101 1B", "409 CONFLICT SEAT_UNAVAILABLE")
    ask(b, "PAY H3", "409 CONFLICT HOLD_NOT_FOUND")
    ask(a, "PAY H1", "409 CONFLICT HOLD_NOT_FOUND")


@group("basic")
def test_login_rules(ctx):
    """LOGIN: sai thông tin -> 401; kết nối đã đăng nhập -> ALREADY_LOGGED_IN; tài khoản đang dùng nơi khác -> ACCOUNT_IN_USE"""
    a, b = hello(ctx, "A"), hello(ctx, "B")
    ask(a, "LOGIN user05 123456", "200 OK")
    ask(a, "LOGIN user05 123456", "409 CONFLICT ALREADY_LOGGED_IN")
    ask(a, "LOGIN user06 000000", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(b, "LOGIN user05 123456", "409 CONFLICT ACCOUNT_IN_USE")
    ask(b, "LOGIN user06 123456", "200 OK")
    ask(a, "MYHOLDS", "200 OK NONE")


@group("basic")
def test_quit(ctx):
    """QUIT: 200 OK rồi đóng, không cần đăng nhập; QUIT thừa tham số là 400; QUIT trả tài khoản"""
    a = hello(ctx)
    ask(a, "QUIT x", "400 BAD_REQUEST")
    ask(a, "QUIT", "200 OK")
    a.expect_closed()
    b, c = login(ctx, "user07"), hello(ctx, "C")
    ask(c, "LOGIN user07 123456", "409 CONFLICT ACCOUNT_IN_USE")
    ask(b, "QUIT", "200 OK")
    b.expect_closed()
    time.sleep(0.1)
    ask(c, "LOGIN user07 123456", "200 OK")


@group("basic")
@cases("quit", "close", "reset", title="Rời đi bằng {0}: lượt HELD biến mất, lượt PAID còn")
def test_leaving_releases_held_keeps_paid(ctx, how):
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "HOLD VN101 1A,1B", "200 OK H1")
    ask(a, "HOLD VN101 2A", "200 OK H2")
    ask(a, "PAY H2", "200 OK H2 PAID")
    ask(a, "HOLD VN101 3A", "200 OK H3")
    ask(b, "SEATS VN101", seats_without("VN101", "1A", "1B", "2A", "3A"))
    if how == "quit":
        ask(a, "QUIT", "200 OK")
        a.expect_closed()
    elif how == "close":
        a.close()
    else:
        a.reset()
    time.sleep(0.25)
    ask(b, "SEATS VN101", seats_without("VN101", "2A"))  # chỉ ghế đã PAID còn bị giữ
    ask(b, "HOLD VN101 1A,1B,3A", "200 OK H4")
    a = login(ctx, "user01", "lai")
    ask(a, "MYHOLDS", "200 OK H2:PAID")
    ask(a, "PAY H1", "409 CONFLICT HOLD_NOT_FOUND")
    ask(a, "HOLD VN101 3B", "200 OK H5")


@group("basic")
def test_failed_commands_change_nothing(ctx):
    """Lệnh lỗi không đổi dữ liệu và không làm tăng mã lượt giữ"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "HOLD VN101 1A", "200 OK H1")
    for who, cmd, rep in [(b, "HOLD VN101 1A", "409 CONFLICT SEAT_UNAVAILABLE"), (b, "HOLD VN101 1A,9Z", "409 CONFLICT SEAT_NOT_FOUND"),
                          (b, "HOLD VN101 1A,1A", "400 BAD_REQUEST"), (b, "HOLD XX 1A", "409 CONFLICT FLIGHT_NOT_FOUND"),
                          (b, "PAY H1", "409 CONFLICT HOLD_NOT_FOUND"), (b, "RELEASE H1", "409 CONFLICT HOLD_NOT_FOUND"),
                          (a, "PAY H7", "409 CONFLICT HOLD_NOT_FOUND"), (a, "HOLD VN101 1B,1B", "400 BAD_REQUEST")]:
        ask(who, cmd, rep)
    ask(b, "SEATS VN101", seats_without("VN101", "1A"))
    ask(b, "HOLD VN101 1B", "200 OK H2")


# ------------------------------ thời gian ------------------------------

@group("basic")
@T2
@timeout(12)
def test_hold_expires_after_T(ctx):
    """T = 2: sau 1,2 giây lượt giữ còn nguyên; sau 2,4 giây ghế đã nhả, người khác giữ được; PAY / RELEASE báo HOLD_EXPIRED"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "HOLD VN101 1A,1B", "200 OK H1")
    time.sleep(1.2)
    ask(b, "SEATS VN101", seats_without("VN101", "1A", "1B"))
    ask(b, "HOLD VN101 1A", "409 CONFLICT SEAT_UNAVAILABLE")
    ask(a, "MYHOLDS", "200 OK H1:HELD")
    time.sleep(1.2)
    ask(b, "SEATS VN101", ALL_VN)
    ask(b, "HOLD VN101 1A", "200 OK H2")
    ask(a, "MYHOLDS", "200 OK H1:EXPIRED")
    ask(a, "PAY H1", "409 CONFLICT HOLD_EXPIRED")
    ask(a, "RELEASE H1", "409 CONFLICT HOLD_EXPIRED")
    ask(a, "MYHOLDS", "200 OK H1:EXPIRED")


@group("basic")
@T2
@timeout(12)
def test_pay_in_time_then_never_expires(ctx):
    """PAY kịp thời thì PAID mãi: sau 2,6 giây ghế vẫn thuộc về khách"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "HOLD VN101 1A,1B", "200 OK H1")
    time.sleep(0.4)
    ask(a, "PAY H1", "200 OK H1 PAID")
    time.sleep(2.4)
    ask(b, "SEATS VN101", seats_without("VN101", "1A", "1B"))
    ask(b, "HOLD VN101 1B", "409 CONFLICT SEAT_UNAVAILABLE")
    ask(a, "MYHOLDS", "200 OK H1:PAID")
    ask(a, "PAY H1", "409 CONFLICT ALREADY_PAID")


@group("edge")
@T2
@timeout(12)
def test_expiry_needs_no_command(ctx):
    """Không ai gửi lệnh nào suốt 2,5 giây: lệnh đầu tiên sau đó (của người khác) đã thấy ghế được nhả"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "HOLD VJ202 1A,1B,2A,2B", "200 OK H1")
    time.sleep(2.5)
    ask(b, "HOLD VJ202 2B,1A", "200 OK H2")
    ask(b, "SEATS VJ202", "200 OK 1B,2A")


@group("edge")
@T2
@timeout(12)
def test_each_hold_has_its_own_clock(ctx):
    """Hạn tính riêng từ lúc HOLD của từng lượt (không phải từ lúc đăng nhập hay lượt trước)"""
    a = login(ctx, "user01")
    time.sleep(1.5)  # đã đăng nhập từ lâu: không được tính vào hạn
    ask(a, "HOLD VN101 1A", "200 OK H1")
    time.sleep(1.0)
    ask(a, "HOLD VN101 1B", "200 OK H2")
    time.sleep(1.4)  # H1 giữ 2,4 giây (hết hạn); H2 giữ 1,4 giây (còn)
    ask(a, "MYHOLDS", "200 OK H1:EXPIRED,H2:HELD")
    ask(a, "SEATS VN101", seats_without("VN101", "1B"))
    time.sleep(1.0)  # H2 giữ 2,4 giây
    ask(a, "MYHOLDS", "200 OK H1:EXPIRED,H2:EXPIRED")


@group("edge")
@T2
@timeout(12)
def test_expired_holds_do_not_count_toward_limit(ctx):
    """Lượt EXPIRED không tính vào giới hạn 2 lượt; MYHOLDS vẫn liệt kê chúng"""
    a = login(ctx, "user01")
    ask(a, "HOLD VN101 1A", "200 OK H1")
    ask(a, "HOLD VN101 1B", "200 OK H2")
    ask(a, "HOLD VN101 1C", "409 CONFLICT TOO_MANY_HOLDS")
    time.sleep(2.4)
    ask(a, "HOLD VN101 1C", "200 OK H3")
    ask(a, "HOLD VN101 1A", "200 OK H4")
    ask(a, "HOLD VN101 1B", "409 CONFLICT TOO_MANY_HOLDS")
    ask(a, "MYHOLDS", "200 OK H1:EXPIRED,H2:EXPIRED,H3:HELD,H4:HELD")


@group("edge")
@T2
@timeout(12)
def test_expired_persist_across_reconnect(ctx):
    """Lượt EXPIRED còn trong MYHOLDS sau khi khách đăng xuất rồi đăng nhập lại"""
    a = login(ctx, "user01")
    ask(a, "HOLD VN101 1A", "200 OK H1")
    ask(a, "HOLD VN101 1B", "200 OK H2")
    ask(a, "PAY H2", "200 OK H2 PAID")
    time.sleep(2.4)
    ask(a, "QUIT", "200 OK")
    a.expect_closed()
    time.sleep(0.1)
    a = login(ctx, "user01", "lai")
    ask(a, "MYHOLDS", "200 OK H1:EXPIRED,H2:PAID")
    ask(a, "PAY H1", "409 CONFLICT HOLD_EXPIRED")


@group("edge")
@T2
@timeout(12)
def test_clock_has_subsecond_resolution(ctx):
    """Đồng hồ có độ phân giải dưới 1 giây (không dùng time()): HOLD ngay trước khi sang giây mới, T = 2: sau 1,2 giây lượt giữ vẫn còn, sau 2,4 giây thì hết"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    time.sleep((0.9 - time.time() % 1) % 1)  # canh cho HOLD rơi vào cuối một giây nguyên (x.90)
    ask(a, "HOLD VN101 1A", "200 OK H1")
    time.sleep(1.2)
    ask(b, "HOLD VN101 1A", "409 CONFLICT SEAT_UNAVAILABLE")
    ask(a, "MYHOLDS", "200 OK H1:HELD")
    time.sleep(1.2)
    ask(b, "HOLD VN101 1A", "200 OK H2")


@group("edge")
@T2
@timeout(12)
def test_expired_then_disconnect_keeps_expired(ctx):
    """Lượt đã quá hạn là EXPIRED dù chưa ai gửi lệnh nào: khách rời đi bằng đóng kết nối (không QUIT) thì lượt đó vẫn còn (EXPIRED), không biến mất"""
    a = login(ctx, "user01")
    ask(a, "HOLD VN101 1A", "200 OK H1")
    ask(a, "HOLD VN101 1B", "200 OK H2")
    time.sleep(2.5)
    a.close()
    time.sleep(0.3)
    a = login(ctx, "user01", "lai")
    ask(a, "MYHOLDS", "200 OK H1:EXPIRED,H2:EXPIRED")
    ask(a, "PAY H1", "409 CONFLICT HOLD_EXPIRED")


@group("edge")
@T3
@timeout(12)
def test_T_comes_from_argument(ctx):
    """Server chạy với T = 3: sau 2,5 giây lượt giữ còn, sau 3,5 giây thì hết (T lấy từ tham số dòng lệnh, không cố định)"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "HOLD VN101 1A", "200 OK H1")
    time.sleep(2.5)
    ask(b, "HOLD VN101 1A", "409 CONFLICT SEAT_UNAVAILABLE")
    ask(a, "MYHOLDS", "200 OK H1:HELD")
    time.sleep(1.0)
    ask(b, "HOLD VN101 1A", "200 OK H2")
    ask(a, "MYHOLDS", "200 OK H1:EXPIRED")


@group("concurrency")
@T2
@timeout(15)
def test_race_at_expiry(ctx):
    """Hai khách cùng giữ ghế vừa hết hạn: đúng một người được; ghế của người thắng không hết hạn sớm"""
    a = login(ctx, "user01")
    ask(a, "HOLD VN101 1A", "200 OK H1")
    cs = [login(ctx, f"user{i:02d}", f"c{i}") for i in range(2, 12)]
    time.sleep(2.4)
    for c in cs:
        c.send_line("HOLD VN101 1A")
    got = [c.recv_line(2) for c in cs]
    wins = [g for g in got if g.startswith("200 OK H")]
    if len(wins) != 1 or any(g not in wins + ["409 CONFLICT SEAT_UNAVAILABLE"] for g in got):
        raise Fail(WA, f"ghế vừa hết hạn phải được trao cho đúng một khách, nhận {sorted(set(got))}")
    time.sleep(1.0)
    ask(a, "HOLD VN101 1A", "409 CONFLICT SEAT_UNAVAILABLE")  # lượt mới (còn ~1 giây) vẫn giữ ghế


# ------------------------------ biên ------------------------------

@group("edge")
@cases("user01", "user09", "user10", "user19", "user32", title="LOGIN {0}: hợp lệ")
def test_valid_users(ctx, user):
    c = hello(ctx)
    ask(c, f"LOGIN {user} 123456", "200 OK")
    ask(c, "MYHOLDS", "200 OK NONE")


@group("edge")
@cases("user00 123456", "user33 123456", "user1 123456", "user001 123456", "User01 123456", "USER01 123456", "user01x 123456",
       "xuser01 123456", "admin 123456", "user01 12345", "user01 1234567", "user01 123456x", "user01 000000", "user0a 123456",
       "user-1 123456", title="LOGIN {0}: 401")
def test_invalid_logins(ctx, cred):
    c = hello(ctx)
    ask(c, f"LOGIN {cred}", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(c, "MYHOLDS", NOT_LOGGED)


@group("edge")
@cases(*[(s,) for s in ["1A", "2C", "3A,3B,3C", "1A,1B,1C,2A", "2B,1A", "3C,3B,3A,2C"]], title="HOLD VN101 {0}: hợp lệ")
def test_valid_seat_lists(ctx, s):
    c = login(ctx)
    ask(c, f"HOLD VN101 {s}", "200 OK H1")
    ask(c, "SEATS VN101", seats_without("VN101", *s.split(",")))
    ask(c, "RELEASE H1", "200 OK H1")
    ask(c, "SEATS VN101", ALL_VN)
    ask(c, f"HOLD VN101 {s}", "200 OK H2")


@group("edge")
@cases("1A,1B,1C,2A,2B", "1A,1A", "1A,1B,1A", "1A,,1B", "1A,", ",1A", ",", "", "0A", "1a", "A1", "11", "1AB", "A", "1", "9", "@A", "1[", "1@", ":A", "/A",
       "1`", "9@", "1_", "1\xc1", "1A;1B", "1A.1B", "1,A", "1A ,1B", "10A", "1A1B", title="HOLD VN101 {0}: 400")
def test_invalid_seat_lists(ctx, s):
    c = login(ctx)
    ask(c, f"HOLD VN101 {s}", "400 BAD_REQUEST")
    ask(c, "MYHOLDS", "200 OK NONE")
    ask(c, "SEATS VN101", ALL_VN)


@group("edge")
@cases("9Z", "3D", "4A", "1Z", "9A,1A", "1A,9Z", "3A", title="HOLD VJ202 {0}: ghế không tồn tại")
def test_seat_not_found(ctx, s):
    c = login(ctx)
    ask(c, f"HOLD VJ202 {s}", "409 CONFLICT SEAT_NOT_FOUND")
    ask(c, "SEATS VJ202", ALL_VJ)


@group("edge")
@cases("H1", "H2", title="PAY/RELEASE {0}: hợp lệ")
def test_valid_hold_ids(ctx, hid):
    c = login(ctx)
    ask(c, "HOLD VN101 1A", "200 OK H1")
    ask(c, "HOLD VN101 1B", "200 OK H2")
    ask(c, f"PAY {hid}", f"200 OK {hid} PAID")
    ask(c, f"RELEASE {hid}", "409 CONFLICT ALREADY_PAID")


@group("edge")
@cases("H0", "H00", "H01", "H100000", "H123456", "h1", "H", "1", "HH1", "H1x", "xH1", "H-1", "H+1", "H1.0", "H 1", "H1,H2", "H\xb2", "#1", title="PAY/RELEASE {0}: 400")
def test_invalid_hold_ids(ctx, hid):
    c = login(ctx)
    ask(c, "HOLD VN101 1A", "200 OK H1")
    ask(c, f"PAY {hid}", "400 BAD_REQUEST")
    ask(c, f"RELEASE {hid}", "400 BAD_REQUEST")
    ask(c, "MYHOLDS", "200 OK H1:HELD")


@group("edge")
@cases("H2", "H10", "H99999", "H12345", title="PAY/RELEASE {0}: đúng cú pháp nhưng chưa có lượt giữ")
def test_hold_id_not_found(ctx, hid):
    c = login(ctx)
    ask(c, "HOLD VN101 1A", "200 OK H1")
    ask(c, f"PAY {hid}", "409 CONFLICT HOLD_NOT_FOUND")
    ask(c, f"RELEASE {hid}", "409 CONFLICT HOLD_NOT_FOUND")


@group("edge")
@cases("vn101", "Vn101", "VN102", "VN10", "VN1011", "VJ201", "XX999", "V", "101", "VN-101", "VJ202x", "VN101,VJ202", title="chuyến {0}: không tồn tại")
def test_flight_not_found(ctx, f):
    c = login(ctx)
    ask(c, f"SEATS {f}", "409 CONFLICT FLIGHT_NOT_FOUND")
    ask(c, f"HOLD {f} 1A", "409 CONFLICT FLIGHT_NOT_FOUND")
    ask(c, f"HOLD {f} 9Z", "409 CONFLICT FLIGHT_NOT_FOUND")


@group("edge")
def test_token_counts_and_case(ctx):
    """Sai số thành phần, sai hoa thường, lệnh lạ: 400"""
    script(ctx, ["LOGIN", "LOGIN user01", "LOGIN user01 123456 x", "login user01 123456", "LOGIN user01 123456", "SEATS", "SEATS VN101 x", "seats VN101",
                 "HOLD", "HOLD VN101", "HOLD VN101 1A x", "hold VN101 1A", "PAY", "PAY H1 x", "pay H1", "RELEASE", "RELEASE H1 x", "release H1", "MYHOLDS x",
                 "myholds", "CANCEL H1", "BUY VN101 1A", "LISTX", "QUIT now", "SEATS VN101", "MYHOLDS"], pipelined=True)


@group("edge")
def test_blank_and_garbage_lines(ctx):
    """Dòng trống và dòng rác khi chưa/đã đăng nhập: 400"""
    script(ctx, ["", " ", "\t", "SEATS VN101\t", "LOGIN user01 123456", "", "HOLD  VN101 1A", "HOLD VN101 1A ", " HOLD VN101 1A", "HOLD VN101 1A", "MYHOLDS"],
           pipelined=True)


@group("edge")
def test_long_line(ctx):
    """Dòng rất dài (900 byte) là 400 và không làm hỏng các lệnh sau"""
    c = login(ctx)
    ask(c, "HOLD VN101 " + "1A," * 300, "400 BAD_REQUEST")
    ask(c, "SEATS " + "V" * 900, "409 CONFLICT FLIGHT_NOT_FOUND")
    ask(c, "PAY H" + "9" * 900, "400 BAD_REQUEST")
    ask(c, "HOLD VN101 2A", "200 OK H1")


@group("edge")
def test_long_line_in_pieces(ctx):
    """Lệnh dài ~900 byte đến thành nhiều mảnh cách nhau: ghép đúng rồi mới trả lời"""
    c = login(ctx)
    line = "SEATS " + "V" * 890
    c.send(line[:300])
    time.sleep(0.15)
    c.send(line[300:700])
    time.sleep(0.15)
    c.expect_silence(0.1)
    c.send(line[700:] + chr(10))
    c.expect_line("409 CONFLICT FLIGHT_NOT_FOUND")
    ask(c, "HOLD VN101 3C", "200 OK H1")


@group("edge")
@timeout(15)
def test_many_hold_release_cycles(ctx):
    """3000 lần HOLD rồi RELEASE (dồn lệnh): mã tăng tới H3000, ghế luôn được nhả"""
    c = login(ctx)
    for start in range(1, 3001, 500):
        stop = min(start + 500, 3001)
        c.send("".join(f"HOLD VN101 1A,3C\nRELEASE H{i}\n" for i in range(start, stop)))
        for i in range(start, stop):
            c.expect_line(f"200 OK H{i}", 4)
            c.expect_line(f"200 OK H{i}", 4)
    ask(c, "SEATS VN101", ALL_VN)
    ask(c, "MYHOLDS", "200 OK NONE")


# ------------------------------ ngắt kết nối ------------------------------

@group("robust")
def test_reset_releases_account_and_holds(ctx):
    """Mất kết nối đột ngột (RST): tài khoản và ghế đang giữ được trả; đăng nhập lại và giữ lại đúng ghế đó"""
    a = login(ctx, "user01")
    ask(a, "HOLD VN101 1A,1B", "200 OK H1")
    a.reset()
    time.sleep(0.25)
    b = login(ctx, "user01")
    ask(b, "MYHOLDS", "200 OK NONE")
    ask(b, "SEATS VN101", ALL_VN)
    ask(b, "HOLD VN101 1A,1B", "200 OK H2")


@group("robust")
def test_close_releases_for_others(ctx):
    """Khách đóng kết nối mà không QUIT: ghế đang giữ cho người khác ngay"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "HOLD VN101 3A,3B,3C", "200 OK H1")
    ask(b, "HOLD VN101 3A", "409 CONFLICT SEAT_UNAVAILABLE")
    a.close()
    time.sleep(0.25)
    ask(b, "HOLD VN101 3A", "200 OK H2")


@group("robust")
def test_half_close_releases_after_replies(ctx):
    """Client gửi HOLD rồi đóng chiều gửi: vẫn nhận phản hồi, sau đó server đóng và giải phóng"""
    a = login(ctx, "user01")
    a.send("HOLD VJ202 1A\nMYHOLDS\n")
    a.shutdown_write()
    a.expect_line("200 OK H1")
    a.expect_line("200 OK H1:HELD")
    a.expect_closed()
    time.sleep(0.2)
    b = login(ctx, "user02")
    ask(b, "SEATS VJ202", ALL_VJ)


@group("robust")
def test_new_connection_not_logged_in_after_reuse(ctx):
    """Kết nối mới nhận lại chỗ của kết nối cũ không thừa hưởng đăng nhập hay lượt giữ"""
    for k in range(3):
        a = login(ctx, "user01", f"cu{k}")
        ask(a, "HOLD VN101 1A", f"200 OK H{k + 1}")
        a.reset() if k % 2 else a.close()
        time.sleep(0.2)
        b = hello(ctx, f"moi{k}")
        ask(b, "MYHOLDS", NOT_LOGGED)
        ask(b, f"PAY H{k + 1}", NOT_LOGGED)
        b.close()
        time.sleep(0.1)


@group("robust")
@timeout(15)
def test_account_churn(ctx):
    """60 lượt: đăng nhập user01, giữ ghế, rồi rời đi (QUIT / close / RST xen kẽ): ghế và tài khoản luôn được trả"""
    for i in range(60):
        c = login(ctx, "user01", f"c{i}")
        ask(c, "SEATS VJ202", ALL_VJ)
        ask(c, "HOLD VJ202 1A,2B", f"200 OK H{i + 1}")
        if i % 3 == 0:
            ask(c, "QUIT", "200 OK")
            c.expect_closed()
        elif i % 3 == 1:
            c.close()
        else:
            c.reset()
        time.sleep(0.1 if i % 10 == 9 else 0.05)
    d = login(ctx, "user01", "cuoi")
    ask(d, "SEATS VJ202", ALL_VJ)
    ask(d, "MYHOLDS", "200 OK NONE")


# ------------------------------ đồng thời ------------------------------

def send_all(cs, cmd):
    for c in cs:
        c.send_line(cmd)


@group("concurrency")
@timeout(20)
def test_race_same_seat(ctx):
    """32 client cùng HOLD một ghế: đúng một client thành công, 31 client nhận SEAT_UNAVAILABLE (3 vòng, ghế khác nhau)"""
    cs = [login(ctx, f"user{i:02d}", f"c{i}") for i in range(1, 33)]
    for rnd, seat in enumerate(("1A", "3C", "2B")):
        send_all(cs, f"HOLD VN101 {seat}")
        got = [c.recv_line(2) for c in cs]
        win = [i for i, g in enumerate(got) if g.startswith("200 OK H")]
        if len(win) != 1 or any(not g.startswith("200 OK H") and g != "409 CONFLICT SEAT_UNAVAILABLE" for g in got):
            raise Fail(WA, f"vòng {rnd}: HOLD {seat} phải thành công đúng một lần, nhận {sorted(set(got))} ({len(win)} thành công)")
        ask(cs[0], "SEATS VN101", seats_without("VN101", seat))
        hid = got[win[0]][7:]
        ask(cs[win[0]], f"RELEASE {hid}", f"200 OK {hid}")
        ask(cs[0], "SEATS VN101", ALL_VN)


@group("concurrency")
@timeout(20)
def test_race_overlapping_sets_atomic(ctx):
    """32 client cùng giữ các tập ghế chồng lên nhau: các lượt thành công không trùng ghế, mỗi lượt thất bại đều vướng một ghế đã có chủ, SEATS khớp"""
    rng = ctx.rng
    cs = [login(ctx, f"user{i:02d}", f"c{i}") for i in range(1, 33)]
    seats = H.FLIGHTS["VN101"]
    wants = [rng.sample(seats, rng.randint(1, 3)) for _ in cs]
    for c, w in zip(cs, wants):
        c.send_line("HOLD VN101 " + ",".join(w))
    taken = set()
    wins = 0
    got = [c.recv_line(2) for c in cs]
    for w, g in zip(wants, got):
        if g.startswith("200 OK H"):
            if taken & set(w):
                raise Fail(WA, f"ghế {sorted(taken & set(w))} được trao cho hai khách")
            taken |= set(w)
            wins += 1
        elif g != "409 CONFLICT SEAT_UNAVAILABLE":
            raise Fail(WA, f"HOLD {w} nhận {g!r}")
    for w, g in zip(wants, got):
        if g.startswith("409") and not (set(w) & taken):
            raise Fail(WA, f"HOLD {w} bị từ chối dù không ghế nào có chủ (các ghế đã giữ: {sorted(taken)})")
    if wins == 0:
        raise Fail(WA, "không ai giữ được ghế nào")
    ask(cs[0], "SEATS VN101", seats_without("VN101", *taken))
    ids = sorted(int(g[8:]) for g in got if g.startswith("200 OK H"))
    if ids != list(range(1, wins + 1)):
        raise Fail(WA, f"mã lượt giữ phải liên tục H1..H{wins}, nhận {ids}")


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
            raise Fail(WA, f"LOGIN {user} đồng thời phải thành công đúng một lần, nhận {sorted(set(got))} ({len(ok)} thành công)")
        ask(cs[ok[0]], "QUIT", "200 OK")
        for c in cs:
            c.close()
        time.sleep(0.2)


@group("concurrency")
@timeout(25)
def test_random_workers_invariants(ctx):
    """32 client dồn ngẫu nhiên HOLD/PAY/RELEASE/SEATS/MYHOLDS trên VJ202: không ghế nào có hai chủ; SEATS cuối khớp tập ghế còn lại"""
    rng = ctx.rng
    cs = [login(ctx, f"user{i:02d}", f"c{i}") for i in range(1, 33)]
    plans = []
    for c in cs:
        plan = [rng.choice(["HOLD VJ202 1A", "HOLD VJ202 1B", "HOLD VJ202 2A", "HOLD VJ202 2B", "HOLD VJ202 1A,2B", "SEATS VJ202", "MYHOLDS",
                            f"PAY H{rng.randint(1, 40)}", f"RELEASE H{rng.randint(1, 40)}"]) for _ in range(60)]
        plans.append(plan)
        c.send("".join(x + "\n" for x in plan))
    paid = set()
    for c, plan in zip(cs, plans):
        for cmd in plan:
            g = c.recv_line(4)
            if cmd.startswith("HOLD"):
                if not (g.startswith("200 OK H") or g in ("409 CONFLICT SEAT_UNAVAILABLE", "409 CONFLICT TOO_MANY_HOLDS")):
                    raise Fail(WA, f"{c.name}: {cmd} nhận {g!r}")
            elif cmd.startswith("PAY"):
                if not (g.endswith("PAID") or g in ("409 CONFLICT HOLD_NOT_FOUND", "409 CONFLICT ALREADY_PAID")):
                    raise Fail(WA, f"{c.name}: {cmd} nhận {g!r}")
            elif cmd.startswith("RELEASE"):
                if not (g.startswith("200 OK H") or g in ("409 CONFLICT HOLD_NOT_FOUND", "409 CONFLICT ALREADY_PAID")):
                    raise Fail(WA, f"{c.name}: {cmd} nhận {g!r}")
            elif not g.startswith("200 OK"):
                raise Fail(WA, f"{c.name}: {cmd} nhận {g!r}")
    # mọi khách xem cùng một tập ghế còn sẵn; mỗi khách có tối đa 2 lượt HELD
    views = set()
    for c in cs:
        c.send_line("SEATS VJ202")
        views.add(c.recv_line(2))
        c.send_line("MYHOLDS")
        mine = c.recv_line(2)
        if mine.count(":HELD") > 2:
            raise Fail(WA, f"{c.name}: có hơn 2 lượt HELD: {mine!r}")
    if len(views) != 1:
        raise Fail(WA, f"các khách thấy SEATS khác nhau: {sorted(views)}")


globals().update(exam_server_suite(
    H.Model, H.random_line, ping=H.PING, login="LOGIN user01 123456", login2="LOGIN user02 123456", io=IO,
    script=["LOGIN user01 123456", "SEATS VN101", "HOLD VN101 1A,2B", "SEATS VN101", "MYHOLDS", "HOLD VN101 1C", "HOLD VN101 3A", "PAY H1",
            "RELEASE H2", "MYHOLDS", "LOGIN user02 123456", "SEATS VJ202", "HOLD VJ202 1A", "PAY H9", "QUIT"],
    garbage=["HOLD VN101 1A\xe9", "PAY H1\xff"]))
