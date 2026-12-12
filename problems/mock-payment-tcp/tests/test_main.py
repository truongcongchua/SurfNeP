# Thiết kế: docs/TEST-DESIGN.md. Mô hình: judge/runner/suite_pay.py; phần chung: judge/runner/suite_exam.py.
import time

from njlib import WA, Fail, cases, group, sample, timeout
import suite_pay as P
from suite_exam import Io, ask, exam_server_suite

IO = Io(greet=None, busy_reply=P.BUSY, ping=P.PING)
hello = IO.hello
NOT_LOGGED = P.NOT_LOGGED
FORBIDDEN = P.FORBIDDEN


def login(ctx, user="user01", name=None):
    c = hello(ctx, name or user)
    pw = P.BANK_PASSWORD if user == P.BANK else P.PASSWORD
    ask(c, f"LOGIN {user} {pw}", "200 OK")
    return c


def bank(ctx, name="bank"):
    return login(ctx, P.BANK, name)


def script(ctx, cmds, **kw):
    return IO.check_script(ctx, P.Model, cmds, **kw)


def order(c, amount, code):
    ask(c, f"ORDER {amount}", f"200 OK {code}")


@sample
def test_example(ctx):
    """Ví dụ trong đề: khách tạo đơn, bank xác nhận, xác nhận lặp"""
    a, b = login(ctx, "user01"), bank(ctx)
    ask(a, "LIST", "200 OK NONE")
    ask(a, "ORDER 150000", "200 OK ORD0001")
    ask(a, "STATUS ORD0001", "200 OK ORD0001 PENDING 150000")
    ask(b, "CONFIRM ORD0001 150000 SUCCESS", "200 OK ORD0001 PAID")
    ask(b, "CONFIRM ORD0001 150000 SUCCESS", "200 OK ORD0001 PAID ALREADY")
    ask(b, "CONFIRM ORD0001 150000 FAIL", "409 CONFLICT ALREADY_FINAL")
    ask(a, "LIST", "200 OK ORD0001:PAID")
    ask(a, "QUIT", "200 OK")
    a.expect_closed()


@sample
def test_each_error_code(ctx):
    """Mỗi mã lỗi một lần"""
    a, b = hello(ctx, "A"), hello(ctx, "B")
    ask(a, "HELLO", "400 BAD_REQUEST")
    ask(a, "ORDER 5", NOT_LOGGED)
    ask(a, "LOGIN user01 sai", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(a, "LOGIN user01 123456", "200 OK")
    ask(a, "LOGIN user02 123456", "409 CONFLICT ALREADY_LOGGED_IN")
    ask(b, "LOGIN user01 123456", "409 CONFLICT ACCOUNT_IN_USE")
    ask(b, "LOGIN bank bank123", "200 OK")
    ask(a, "CONFIRM ORD0001 5 SUCCESS", FORBIDDEN)
    ask(b, "ORDER 5", FORBIDDEN)
    ask(a, "STATUS ORD0001", "409 CONFLICT ORDER_NOT_FOUND")
    ask(a, "ORDER 5", "200 OK ORD0001")
    ask(b, "CONFIRM ORD0001 6 SUCCESS", "409 CONFLICT AMOUNT_MISMATCH")
    ask(b, "CONFIRM ORD0001 5 SUCCESS", "200 OK ORD0001 PAID")
    ask(a, "CANCEL ORD0001", "409 CONFLICT ALREADY_FINAL")
    c = login(ctx, "user02")
    ask(c, "STATUS ORD0001", "409 CONFLICT NOT_YOUR_ORDER")


@group("basic")
def test_silent_until_first_command(ctx):
    """Server không gửi gì khi client mới kết nối (không có lời chào)"""
    c = ctx.connect(name="im lang")
    c.expect_silence(0.4)
    ask(c, "LIST", NOT_LOGGED)


@group("basic")
def test_order_flow(ctx):
    """ORDER / STATUS / LIST: mã đơn tăng dần, trạng thái PENDING, số tiền in dạng chuẩn"""
    c = login(ctx)
    ask(c, "LIST", "200 OK NONE")
    order(c, "1000", "ORD0001")
    order(c, "00002000", "ORD0002")
    order(c, "999999999", "ORD0003")
    ask(c, "STATUS ORD0001", "200 OK ORD0001 PENDING 1000")
    ask(c, "STATUS ORD0002", "200 OK ORD0002 PENDING 2000")
    ask(c, "STATUS ORD0003", "200 OK ORD0003 PENDING 999999999")
    ask(c, "LIST", "200 OK ORD0001:PENDING,ORD0002:PENDING,ORD0003:PENDING")


@group("basic")
def test_codes_global_across_users(ctx):
    """Mã đơn đánh số chung cho mọi khách; LIST chỉ hiện đơn của mình; bank xem được mọi đơn"""
    a, b, k = login(ctx, "user01"), login(ctx, "user02"), bank(ctx)
    order(a, "10", "ORD0001")
    order(b, "20", "ORD0002")
    order(a, "30", "ORD0003")
    ask(a, "LIST", "200 OK ORD0001:PENDING,ORD0003:PENDING")
    ask(b, "LIST", "200 OK ORD0002:PENDING")
    ask(k, "STATUS ORD0001", "200 OK ORD0001 PENDING 10")
    ask(k, "STATUS ORD0002", "200 OK ORD0002 PENDING 20")
    ask(k, "STATUS ORD0003", "200 OK ORD0003 PENDING 30")


@group("basic")
def test_confirm_success_and_fail(ctx):
    """SUCCESS -> PAID, FAIL -> FAILED; khách thấy ngay qua STATUS/LIST (kết nối khác của bank xác nhận)"""
    a, k = login(ctx, "user01"), bank(ctx)
    order(a, "100", "ORD0001")
    order(a, "200", "ORD0002")
    ask(k, "CONFIRM ORD0001 100 SUCCESS", "200 OK ORD0001 PAID")
    ask(k, "CONFIRM ORD0002 200 FAIL", "200 OK ORD0002 FAILED")
    ask(a, "STATUS ORD0001", "200 OK ORD0001 PAID 100")
    ask(a, "STATUS ORD0002", "200 OK ORD0002 FAILED 200")
    ask(a, "LIST", "200 OK ORD0001:PAID,ORD0002:FAILED")


@group("basic")
def test_repeated_confirm_is_harmless(ctx):
    """Xác nhận lặp cùng kết quả: ALREADY, không đổi gì; kết quả khác: ALREADY_FINAL; áp dụng cả với FAILED"""
    a, k = login(ctx, "user01"), bank(ctx)
    order(a, "777", "ORD0001")
    order(a, "888", "ORD0002")
    for _ in range(3):
        ask(k, "CONFIRM ORD0001 777 SUCCESS", ["200 OK ORD0001 PAID"] if _ == 0 else ["200 OK ORD0001 PAID ALREADY"])
    ask(k, "CONFIRM ORD0001 777 FAIL", "409 CONFLICT ALREADY_FINAL")
    ask(k, "CONFIRM ORD0002 888 FAIL", "200 OK ORD0002 FAILED")
    ask(k, "CONFIRM ORD0002 888 FAIL", "200 OK ORD0002 FAILED ALREADY")
    ask(k, "CONFIRM ORD0002 888 SUCCESS", "409 CONFLICT ALREADY_FINAL")
    ask(a, "LIST", "200 OK ORD0001:PAID,ORD0002:FAILED")


@group("basic")
def test_amount_mismatch(ctx):
    """Sai số tiền: AMOUNT_MISMATCH, đơn giữ nguyên (cả khi đã PAID, cả với kết quả lặp)"""
    a, k = login(ctx, "user01"), bank(ctx)
    order(a, "1000", "ORD0001")
    for amt in ("999", "1001", "1", "999999999"):
        ask(k, f"CONFIRM ORD0001 {amt} SUCCESS", "409 CONFLICT AMOUNT_MISMATCH")
        ask(k, f"CONFIRM ORD0001 {amt} FAIL", "409 CONFLICT AMOUNT_MISMATCH")
    ask(a, "STATUS ORD0001", "200 OK ORD0001 PENDING 1000")
    ask(k, "CONFIRM ORD0001 01000 SUCCESS", "200 OK ORD0001 PAID")
    ask(k, "CONFIRM ORD0001 999 SUCCESS", "409 CONFLICT AMOUNT_MISMATCH")
    ask(k, "CONFIRM ORD0001 999 FAIL", "409 CONFLICT AMOUNT_MISMATCH")
    ask(a, "STATUS ORD0001", "200 OK ORD0001 PAID 1000")


@group("basic")
def test_cancel(ctx):
    """CANCEL: chỉ chủ đơn, chỉ khi PENDING; đơn đã hủy không bao giờ được xác nhận"""
    a, b, k = login(ctx, "user01"), login(ctx, "user02"), bank(ctx)
    order(a, "5", "ORD0001")
    order(a, "6", "ORD0002")
    ask(b, "CANCEL ORD0001", "409 CONFLICT NOT_YOUR_ORDER")
    ask(a, "CANCEL ORD0001", "200 OK ORD0001 CANCELLED")
    ask(a, "CANCEL ORD0001", "409 CONFLICT ALREADY_FINAL")
    ask(k, "CONFIRM ORD0001 5 SUCCESS", "409 CONFLICT ALREADY_FINAL")
    ask(k, "CONFIRM ORD0001 5 FAIL", "409 CONFLICT ALREADY_FINAL")
    ask(k, "CONFIRM ORD0002 6 SUCCESS", "200 OK ORD0002 PAID")
    ask(a, "CANCEL ORD0002", "409 CONFLICT ALREADY_FINAL")
    ask(a, "LIST", "200 OK ORD0001:CANCELLED,ORD0002:PAID")


@group("basic")
def test_roles(ctx):
    """Khách không CONFIRM được; bank không ORDER / LIST / CANCEL được, nhưng STATUS được"""
    a, k = login(ctx, "user01"), bank(ctx)
    order(a, "5", "ORD0001")
    ask(a, "CONFIRM ORD0001 5 SUCCESS", FORBIDDEN)
    ask(k, "ORDER 5", FORBIDDEN)
    ask(k, "LIST", FORBIDDEN)
    ask(k, "CANCEL ORD0001", FORBIDDEN)
    ask(k, "STATUS ORD0001", "200 OK ORD0001 PENDING 5")
    ask(a, "STATUS ORD0001", "200 OK ORD0001 PENDING 5")


@group("basic")
def test_not_your_order(ctx):
    """Khách xem / hủy đơn của người khác: NOT_YOUR_ORDER và không đổi gì"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    order(a, "5", "ORD0001")
    ask(b, "STATUS ORD0001", "409 CONFLICT NOT_YOUR_ORDER")
    ask(b, "CANCEL ORD0001", "409 CONFLICT NOT_YOUR_ORDER")
    ask(a, "STATUS ORD0001", "200 OK ORD0001 PENDING 5")
    ask(b, "LIST", "200 OK NONE")


@group("basic")
def test_check_priority(ctx):
    """Thứ tự: 400 -> 401 NOT_LOGGED_IN -> 401 FORBIDDEN -> ORDER_NOT_FOUND -> NOT_YOUR_ORDER / AMOUNT_MISMATCH -> ALREADY_FINAL"""
    a, b, k, anon = login(ctx, "user01"), login(ctx, "user02"), bank(ctx), hello(ctx, "anon")
    ask(anon, "ORDER x", "400 BAD_REQUEST")
    ask(anon, "ORDER 5", NOT_LOGGED)
    ask(anon, "STATUS ORD1", "400 BAD_REQUEST")
    ask(anon, "STATUS ORD0001", NOT_LOGGED)
    ask(anon, "CONFIRM ORD0001 5 SUCCESS", NOT_LOGGED)
    ask(a, "CONFIRM ORD0001 5 MAYBE", "400 BAD_REQUEST")
    ask(a, "CONFIRM ORD0001 5 SUCCESS", FORBIDDEN)
    ask(k, "ORDER 0", "400 BAD_REQUEST")
    ask(k, "ORDER 5", FORBIDDEN)
    ask(k, "CANCEL ORD1", "400 BAD_REQUEST")
    ask(k, "CANCEL ORD0001", FORBIDDEN)
    ask(b, "CANCEL ORD0001", "409 CONFLICT ORDER_NOT_FOUND")
    ask(k, "CONFIRM ORD0001 5 SUCCESS", "409 CONFLICT ORDER_NOT_FOUND")
    order(a, "5", "ORD0001")
    ask(b, "CANCEL ORD0001", "409 CONFLICT NOT_YOUR_ORDER")
    ask(k, "CONFIRM ORD0001 6 SUCCESS", "409 CONFLICT AMOUNT_MISMATCH")
    ask(k, "CONFIRM ORD0001 5 SUCCESS", "200 OK ORD0001 PAID")
    ask(k, "CONFIRM ORD0001 6 FAIL", "409 CONFLICT AMOUNT_MISMATCH")  # sai tiền thắng ALREADY_FINAL
    ask(k, "CONFIRM ORD0001 5 FAIL", "409 CONFLICT ALREADY_FINAL")
    ask(b, "STATUS ORD0001", "409 CONFLICT NOT_YOUR_ORDER")


@group("basic")
def test_login_rules(ctx):
    """LOGIN: sai thông tin -> 401; kết nối đã đăng nhập -> ALREADY_LOGGED_IN; tài khoản đang dùng nơi khác -> ACCOUNT_IN_USE; bank dùng mật khẩu riêng"""
    a, b = hello(ctx, "A"), hello(ctx, "B")
    ask(a, "LOGIN user05 123456", "200 OK")
    ask(a, "LOGIN user05 123456", "409 CONFLICT ALREADY_LOGGED_IN")
    ask(a, "LOGIN bank bank123", "409 CONFLICT ALREADY_LOGGED_IN")
    ask(a, "LOGIN user06 000000", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(b, "LOGIN user05 123456", "409 CONFLICT ACCOUNT_IN_USE")
    ask(b, "LOGIN bank 123456", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(b, "LOGIN user06 bank123", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(b, "LOGIN bank bank123", "200 OK")
    ask(hello(ctx, "C"), "LOGIN bank bank123", "409 CONFLICT ACCOUNT_IN_USE")
    ask(a, "STATUS ORD0001", "409 CONFLICT ORDER_NOT_FOUND")  # A vẫn là khách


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
def test_orders_survive_disconnect(ctx):
    """Đơn còn nguyên sau khi khách ngắt kết nối (QUIT, close, RST); đăng nhập lại vẫn thấy và vẫn là chủ đơn"""
    k = bank(ctx)
    a = login(ctx, "user01", "a1")
    order(a, "100", "ORD0001")
    ask(a, "QUIT", "200 OK")
    a.expect_closed()
    a = login(ctx, "user01", "a2")
    order(a, "200", "ORD0002")
    a.close()
    time.sleep(0.2)
    a = login(ctx, "user01", "a3")
    order(a, "300", "ORD0003")
    a.reset()
    time.sleep(0.2)
    a = login(ctx, "user01", "a4")
    ask(a, "LIST", "200 OK ORD0001:PENDING,ORD0002:PENDING,ORD0003:PENDING")
    ask(k, "CONFIRM ORD0002 200 SUCCESS", "200 OK ORD0002 PAID")
    ask(a, "CANCEL ORD0003", "200 OK ORD0003 CANCELLED")
    b = login(ctx, "user02")
    ask(b, "STATUS ORD0001", "409 CONFLICT NOT_YOUR_ORDER")
    ask(b, "LIST", "200 OK NONE")


@group("basic")
def test_bank_confirms_after_customer_left(ctx):
    """Khách đã rời đi: bank vẫn xác nhận được (IPN đến muộn), lần sau khách đăng nhập thấy PAID"""
    k = bank(ctx)
    a = login(ctx, "user01")
    order(a, "5000", "ORD0001")
    a.close()
    time.sleep(0.2)
    ask(k, "CONFIRM ORD0001 5000 SUCCESS", "200 OK ORD0001 PAID")
    a = login(ctx, "user01", "lai")
    ask(a, "STATUS ORD0001", "200 OK ORD0001 PAID 5000")


@group("basic")
def test_failed_commands_change_nothing(ctx):
    """Lệnh lỗi không đổi dữ liệu"""
    a, b, k = login(ctx, "user01"), login(ctx, "user02"), bank(ctx)
    order(a, "100", "ORD0001")
    for who, cmd, rep in [(b, "CANCEL ORD0001", "409 CONFLICT NOT_YOUR_ORDER"), (b, "CONFIRM ORD0001 100 SUCCESS", FORBIDDEN),
                          (k, "CONFIRM ORD0001 101 SUCCESS", "409 CONFLICT AMOUNT_MISMATCH"),
                          (k, "CONFIRM ORD0001 100 MAYBE", "400 BAD_REQUEST"), (a, "ORDER 0", "400 BAD_REQUEST"),
                          (a, "ORDER 1000000000", "400 BAD_REQUEST"), (k, "ORDER 5", FORBIDDEN)]:
        ask(who, cmd, rep)
    ask(a, "STATUS ORD0001", "200 OK ORD0001 PENDING 100")
    ask(a, "LIST", "200 OK ORD0001:PENDING")
    ask(b, "LIST", "200 OK NONE")
    order(b, "7", "ORD0002")  # các lệnh lỗi không làm tăng mã đơn


# ------------------------------ biên ------------------------------

@group("edge")
@cases("user01", "user09", "user10", "user19", "user32", title="LOGIN {0}: hợp lệ")
def test_valid_users(ctx, user):
    c = hello(ctx)
    ask(c, f"LOGIN {user} 123456", "200 OK")
    ask(c, "LIST", "200 OK NONE")


@group("edge")
@cases("user00 123456", "user33 123456", "user33 bank123", "user00 bank123", "user1 123456", "user001 123456", "User01 123456", "USER01 123456", "user01x 123456",
       "xuser01 123456", "admin 123456", "Bank bank123", "BANK bank123", "bank1 bank123", "ban bank123", "user01 12345",
       "user01 1234567", "user01 123456x", "user01 bank123", "bank 123456", "bank bank12", "bank bank1234", "bank Bank123",
       "user0a 123456", "user-1 123456", title="LOGIN {0}: 401")
def test_invalid_logins(ctx, cred):
    c = hello(ctx)
    ask(c, f"LOGIN {cred}", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(c, "LIST", NOT_LOGGED)


@group("edge")
@cases("1", "5", "05", "000000005", "999999999", "123456789", "100000000", "010", title="ORDER {0}: hợp lệ")
def test_valid_amounts(ctx, tok):
    c = login(ctx)
    ask(c, f"ORDER {tok}", "200 OK ORD0001")
    ask(c, "STATUS ORD0001", f"200 OK ORD0001 PENDING {int(tok)}")


@group("edge")
@cases("0", "00", "000000000", "1000000000", "0000000001", "-1", "+1", "1x", "x1", "1.5", "1e3", "0x10", "1,000", "٣",
       title="ORDER {0}: 400")
def test_invalid_amounts(ctx, tok):
    c = login(ctx)
    ask(c, f"ORDER {tok}", "400 BAD_REQUEST")
    ask(c, "LIST", "200 OK NONE")


@group("edge")
@cases("ORD0001", "ORD0002", "ORD0003", title="STATUS {0}: hợp lệ")
def test_valid_codes(ctx, code):
    c = login(ctx)
    for a in ("1", "2", "3"):
        ask(c, f"ORDER {a}", f"200 OK ORD000{a}")
    ask(c, f"STATUS {code}", f"200 OK {code} PENDING {int(code[3:])}")


@group("edge")
@cases("ORD1", "ORD01", "ORD001", "ORD00001", "ORD000001", "ord0001", "Ord0001", "ORD000a", "ORD-001", "ORD+001", "XRD0001", "0001",
       "ORDER0001", "ORD0001x", "xORD0001", "ORD", "O", title="mã {0}: 400")
def test_invalid_codes(ctx, code):
    a, k = login(ctx), bank(ctx)
    order(a, "5", "ORD0001")
    ask(a, f"STATUS {code}", "400 BAD_REQUEST")
    ask(a, f"CANCEL {code}", "400 BAD_REQUEST")
    ask(k, f"CONFIRM {code} 5 SUCCESS", "400 BAD_REQUEST")
    ask(a, "STATUS ORD0001", "200 OK ORD0001 PENDING 5")


@group("edge")
@cases("ORD0000", "ORD0002", "ORD9999", "ORD0010", title="mã {0}: đúng cú pháp nhưng chưa có đơn")
def test_codes_not_found(ctx, code):
    a, k = login(ctx), bank(ctx)
    order(a, "5", "ORD0001")
    ask(a, f"STATUS {code}", "409 CONFLICT ORDER_NOT_FOUND")
    ask(a, f"CANCEL {code}", "409 CONFLICT ORDER_NOT_FOUND")
    ask(k, f"CONFIRM {code} 5 SUCCESS", "409 CONFLICT ORDER_NOT_FOUND")
    ask(k, f"STATUS {code}", "409 CONFLICT ORDER_NOT_FOUND")


@group("edge")
@cases("SUCCESS", "FAIL", title="CONFIRM kết quả {0}: hợp lệ")
def test_valid_results(ctx, res):
    a, k = login(ctx), bank(ctx)
    order(a, "5", "ORD0001")
    ask(k, f"CONFIRM ORD0001 5 {res}", "200 OK ORD0001 " + ("PAID" if res == "SUCCESS" else "FAILED"))


@group("edge")
@cases("success", "Success", "FAILED", "FAILURE", "OK", "PAID", "SUCCES", "SUCCESS1", "0", "fail", "Fail", title="CONFIRM kết quả {0}: 400")
def test_invalid_results(ctx, res):
    a, k = login(ctx), bank(ctx)
    order(a, "5", "ORD0001")
    ask(k, f"CONFIRM ORD0001 5 {res}", "400 BAD_REQUEST")
    ask(a, "STATUS ORD0001", "200 OK ORD0001 PENDING 5")


@group("edge")
def test_token_counts_and_case(ctx):
    """Sai số thành phần, sai hoa thường, lệnh lạ: 400"""
    script(ctx, ["LOGIN", "LOGIN user01", "LOGIN user01 123456 x", "login user01 123456", "LOGIN user01 123456", "LIST x", "list",
                 "ORDER", "ORDER 1 2", "order 1", "STATUS", "STATUS ORD0001 x", "status ORD0001", "CANCEL", "CANCEL ORD0001 x",
                 "cancel ORD0001", "CONFIRM", "CONFIRM ORD0001", "CONFIRM ORD0001 5", "CONFIRM ORD0001 5 SUCCESS x",
                 "confirm ORD0001 5 SUCCESS", "PAY ORD0001", "REFUND ORD0001", "LISTX", "QUIT now", "LIST", "ORDER 5"], pipelined=True)


@group("edge")
def test_blank_and_garbage_lines(ctx):
    """Dòng trống và dòng rác khi chưa/đã đăng nhập: 400"""
    script(ctx, ["", " ", "\t", "LIST\t", "LOGIN user01 123456", "", "ORDER  5", "ORDER 5 ", " ORDER 5", "ORDER 5", "LIST"], pipelined=True)


@group("edge")
def test_long_line(ctx):
    """Dòng rất dài (900 byte) là 400 và không làm hỏng các lệnh sau"""
    c = login(ctx)
    ask(c, "ORDER " + "9" * 900, "400 BAD_REQUEST")
    ask(c, "STATUS " + "ORD0001" * 120, "400 BAD_REQUEST")
    ask(c, "LOGIN " + "u" * 900 + " 123456", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(c, "ORDER 3", "200 OK ORD0001")


@group("edge")
def test_long_line_in_pieces(ctx):
    """Lệnh dài ~900 byte đến thành nhiều mảnh cách nhau: ghép đúng rồi mới trả lời"""
    c = login(ctx)
    line = "ORDER " + "0" * 800 + "9"
    c.send(line[:300])
    time.sleep(0.15)
    c.send(line[300:700])
    time.sleep(0.15)
    c.expect_silence(0.1)
    c.send(line[700:] + chr(10))
    c.expect_line("400 BAD_REQUEST")
    ask(c, "ORDER 2", "200 OK ORD0001")


@group("edge")
def test_many_orders_one_customer(ctx):
    """300 đơn của một khách: mã liên tục, LIST dài đủ 300 phần tử trong một dòng"""
    c = login(ctx)
    c.send("".join(f"ORDER {i}\n" for i in range(1, 301)))
    for i in range(1, 301):
        c.expect_line(f"200 OK ORD{i:04d}", 3)
    k = bank(ctx)
    for i in range(1, 301, 3):
        ask(k, f"CONFIRM ORD{i:04d} {i} SUCCESS", f"200 OK ORD{i:04d} PAID")
    want = ",".join(f"ORD{i:04d}:{'PAID' if i % 3 == 1 else 'PENDING'}" for i in range(1, 301))
    ask(c, "LIST", "200 OK " + want)


@group("edge")
def test_order_numbers_up_to_9999(ctx):
    """Tới ORD9999: mã 4 chữ số, đơn cuối vẫn tra cứu và xác nhận được"""
    c, k = login(ctx), bank(ctx)
    for start in range(1, 10000, 500):
        stop = min(start + 500, 10000)
        c.send("ORDER 1\n" * (stop - start))
        for i in range(start, stop):
            c.expect_line(f"200 OK ORD{i:04d}", 5)
    ask(c, "STATUS ORD9999", "200 OK ORD9999 PENDING 1")
    ask(k, "CONFIRM ORD9999 1 SUCCESS", "200 OK ORD9999 PAID")
    ask(c, "STATUS ORD0001", "200 OK ORD0001 PENDING 1")


# ------------------------------ ngắt kết nối ------------------------------

@group("robust")
def test_reset_releases_account(ctx):
    """Mất kết nối đột ngột (RST): tài khoản được trả, đăng nhập lại ngay được; đơn vẫn còn"""
    a = login(ctx, "user01")
    order(a, "5", "ORD0001")
    a.reset()
    time.sleep(0.25)
    b = login(ctx, "user01")
    ask(b, "LIST", "200 OK ORD0001:PENDING")


@group("robust")
def test_close_releases_bank(ctx):
    """Bank đóng kết nối mà không QUIT: kết nối khác đăng nhập bank được; bank cũ không để lại quyền gì"""
    k1 = bank(ctx, "k1")
    a = login(ctx, "user01")
    order(a, "9", "ORD0001")
    k1.close()
    time.sleep(0.25)
    k2 = bank(ctx, "k2")
    ask(k2, "CONFIRM ORD0001 9 SUCCESS", "200 OK ORD0001 PAID")


@group("robust")
def test_half_close_releases_after_replies(ctx):
    """Client gửi ORDER rồi đóng chiều gửi: vẫn nhận phản hồi, sau đó server đóng và giải phóng tài khoản"""
    a = login(ctx, "user01")
    a.send("ORDER 5\nLIST\n")
    a.shutdown_write()
    a.expect_line("200 OK ORD0001")
    a.expect_line("200 OK ORD0001:PENDING")
    a.expect_closed()
    time.sleep(0.2)
    b = login(ctx, "user01", "lai")
    ask(b, "STATUS ORD0001", "200 OK ORD0001 PENDING 5")


@group("robust")
def test_new_connection_not_logged_in_after_reuse(ctx):
    """Kết nối mới nhận lại chỗ của kết nối cũ (kể cả bank) không thừa hưởng đăng nhập hay quyền"""
    for k in range(3):
        a = bank(ctx, f"cu{k}") if k % 2 == 0 else login(ctx, "user01", f"cu{k}")
        a.reset() if k % 2 else a.close()
        time.sleep(0.2)
        b = hello(ctx, f"moi{k}")
        ask(b, "ORDER 5", NOT_LOGGED)
        ask(b, "CONFIRM ORD0001 5 SUCCESS", NOT_LOGGED)
        b.close()
        time.sleep(0.1)


@group("robust")
@timeout(15)
def test_account_churn(ctx):
    """60 lượt: đăng nhập user01, tạo đơn, rời đi (QUIT / close / RST xen kẽ): đơn tích lũy, tài khoản luôn được trả"""
    for i in range(60):
        c = login(ctx, "user01", f"c{i}")
        ask(c, f"ORDER {i + 1}", f"200 OK ORD{i + 1:04d}")
        if i % 3 == 0:
            ask(c, "QUIT", "200 OK")
            c.expect_closed()
        elif i % 3 == 1:
            c.close()
        else:
            c.reset()
        time.sleep(0.1 if i % 10 == 9 else 0.05)
    d = login(ctx, "user01", "cuoi")
    ask(d, "LIST", "200 OK " + ",".join(f"ORD{i:04d}:PENDING" for i in range(1, 61)))


# ------------------------------ đồng thời ------------------------------

def send_all(cs, cmd):
    for c in cs:
        c.send_line(cmd)


@group("concurrency")
@timeout(20)
def test_race_order_codes(ctx):
    """32 khách cùng ORDER dồn dập: mã đơn không trùng, liên tục 1..N; mỗi đơn đúng chủ và đúng số tiền"""
    cs = [login(ctx, f"user{i:02d}", f"c{i}") for i in range(1, 33)]
    per = 25
    for i, c in enumerate(cs, 1):
        c.send("".join(f"ORDER {i * 1000 + j}\n" for j in range(per)))
    seen = {}
    for i, c in enumerate(cs, 1):
        for j in range(per):
            g = c.recv_line(4)
            if not g.startswith("200 OK ORD"):
                raise Fail(WA, f"c{i}: ORDER nhận {g!r}")
            k = int(g[10:])
            if k in seen:
                raise Fail(WA, f"mã ORD{k:04d} được cấp cho hai đơn")
            seen[k] = (i, i * 1000 + j)
    if sorted(seen) != list(range(1, 32 * per + 1)):
        raise Fail(WA, "mã đơn không liên tục từ ORD0001")
    for k in (1, 123, 400, 800):
        i, amt = seen[k]
        ask(cs[i - 1], f"STATUS ORD{k:04d}", f"200 OK ORD{k:04d} PENDING {amt}")
        other = cs[i % 32]
        ask(other, f"STATUS ORD{k:04d}", "409 CONFLICT NOT_YOUR_ORDER")


@group("concurrency")
@timeout(20)
def test_race_same_account_login(ctx):
    """32 kết nối cùng LOGIN một tài khoản (khách hoặc bank): đúng một kết nối thành công, 31 kết nối nhận ACCOUNT_IN_USE"""
    for user, pw in (("user05", "123456"), ("bank", "bank123")):
        cs = [hello(ctx, f"c{i}") for i in range(32)]
        send_all(cs, f"LOGIN {user} {pw}")
        got = [c.recv_line(2) for c in cs]
        ok = [i for i, g in enumerate(got) if g == "200 OK"]
        if len(ok) != 1 or any(g not in ("200 OK", "409 CONFLICT ACCOUNT_IN_USE") for g in got):
            raise Fail(WA, f"LOGIN {user} đồng thời phải thành công đúng một lần, nhận {sorted(set(got))} ({len(ok)} thành công)")
        ask(cs[ok[0]], "QUIT", "200 OK")
        for c in cs:
            c.close()
        time.sleep(0.25)


@group("concurrency")
@timeout(20)
def test_bank_confirms_while_customers_poll(ctx):
    """Bank xác nhận đơn của 20 khách trong lúc các khách đang STATUS liên tục: mỗi khách thấy PENDING rồi PAID, không bao giờ quay lại PENDING"""
    cs = [login(ctx, f"user{i:02d}", f"c{i}") for i in range(1, 21)]
    k = bank(ctx)
    for i, c in enumerate(cs, 1):
        order(c, str(i * 10), f"ORD{i:04d}")
    for i, c in enumerate(cs, 1):
        c.send(f"STATUS ORD{i:04d}\n" * 30)
    for i in range(1, 21):
        k.send_line(f"CONFIRM ORD{i:04d} {i * 10} SUCCESS")
    for i in range(1, 21):
        k.expect_line(f"200 OK ORD{i:04d} PAID", 3)
    for i, c in enumerate(cs, 1):
        seen_paid = False
        for _ in range(30):
            g = c.recv_line(3)
            if g == f"200 OK ORD{i:04d} PAID {i * 10}":
                seen_paid = True
            elif g == f"200 OK ORD{i:04d} PENDING {i * 10}":
                if seen_paid:
                    raise Fail(WA, f"c{i}: đơn đã PAID nhưng sau đó STATUS lại thấy PENDING")
            else:
                raise Fail(WA, f"c{i}: STATUS nhận {g!r}")
        ask(c, f"STATUS ORD{i:04d}", f"200 OK ORD{i:04d} PAID {i * 10}")


@group("concurrency")
@timeout(20)
def test_duplicate_confirm_storm(ctx):
    """Bank gửi dồn 200 xác nhận lặp của 5 đơn (xen kẽ SUCCESS / FAIL): mỗi đơn đổi trạng thái đúng một lần theo lệnh đầu tiên"""
    a, k = login(ctx, "user01"), bank(ctx)
    for i in range(1, 6):
        order(a, "100", f"ORD{i:04d}")
    cmds, want = [], []
    first = {}
    for n in range(200):
        i = n % 5 + 1
        res = "SUCCESS" if (n // 5 + i) % 3 else "FAIL"
        cmds.append(f"CONFIRM ORD{i:04d} 100 {res}")
        word = "PAID" if res == "SUCCESS" else "FAILED"
        if i not in first:
            first[i] = word
            want.append(f"200 OK ORD{i:04d} {word}")
        elif first[i] == word:
            want.append(f"200 OK ORD{i:04d} {word} ALREADY")
        else:
            want.append("409 CONFLICT ALREADY_FINAL")
    k.send("".join(x + "\n" for x in cmds))
    for w in want:
        k.expect_line(w, 3)
    ask(a, "LIST", "200 OK " + ",".join(f"ORD{i:04d}:{first[i]}" for i in range(1, 6)))


@group("concurrency")
@timeout(25)
def test_random_workers_invariants(ctx):
    """31 khách + bank dồn ngẫu nhiên ORDER/CANCEL/CONFIRM/STATUS: trạng thái cuối khớp LIST; đơn đã PAID/FAILED/CANCELLED không đổi nữa"""
    rng = ctx.rng
    cs = [login(ctx, f"user{i:02d}", f"c{i}") for i in range(1, 32)]
    k = bank(ctx)
    for i, c in enumerate(cs, 1):
        c.send("ORDER 100\nORDER 200\n")
    codes = {}
    for i, c in enumerate(cs, 1):
        for amt in (100, 200):
            g = c.recv_line(3)
            codes[int(g[10:])] = (i, amt)
    plans = []
    for i, c in enumerate(cs, 1):
        mine = [n for n, (o, _) in codes.items() if o == i]
        plan = [rng.choice([f"CANCEL ORD{rng.choice(mine):04d}", f"STATUS ORD{rng.choice(mine):04d}", "LIST"]) for _ in range(20)]
        c.send("".join(x + "\n" for x in plan))
        plans.append(plan)
    kplan = []
    for _ in range(300):
        n = rng.choice(list(codes))
        kplan.append(f"CONFIRM ORD{n:04d} {codes[n][1]} {rng.choice(['SUCCESS', 'FAIL'])}")
    k.send("".join(x + "\n" for x in kplan))
    for line in kplan:
        g = k.recv_line(4)
        if not (g.startswith("200 OK ORD") or g == "409 CONFLICT ALREADY_FINAL"):
            raise Fail(WA, f"{line!r} nhận {g!r}")
    for c, plan in zip(cs, plans):
        for cmd in plan:
            g = c.recv_line(4)
            if cmd.startswith("CANCEL") and not (g.endswith("CANCELLED") or g == "409 CONFLICT ALREADY_FINAL"):
                raise Fail(WA, f"{cmd!r} nhận {g!r}")
            if cmd.startswith("STATUS") and not g.startswith("200 OK ORD"):
                raise Fail(WA, f"{cmd!r} nhận {g!r}")
    final = {}
    for i, c in enumerate(cs, 1):
        c.send_line("LIST")
        g = c.recv_line(3)
        for item in g[7:].split(","):
            code, st = item.split(":")
            final[int(code[3:])] = st
    for n in codes:
        ask(k, f"STATUS ORD{n:04d}", f"200 OK ORD{n:04d} {final[n]} {codes[n][1]}")
        ask(k, f"CONFIRM ORD{n:04d} {codes[n][1]} " + ("SUCCESS" if final[n] == "PAID" else "FAIL"),
            f"200 OK ORD{n:04d} {final[n]} ALREADY" if final[n] in ("PAID", "FAILED") else
            (f"200 OK ORD{n:04d} FAILED" if final[n] == "PENDING" else "409 CONFLICT ALREADY_FINAL"))


globals().update(exam_server_suite(
    P.Model, P.random_line, ping=P.PING, login="LOGIN user01 123456", login2="LOGIN user02 123456", io=IO,
    script=["LOGIN user01 123456", "LIST", "ORDER 150000", "STATUS ORD0001", "ORDER 7", "CANCEL ORD0002", "LIST", "STATUS ORD0002",
            "CONFIRM ORD0001 150000 SUCCESS", "LOGIN user02 123456", "STATUS ORD0003", "ORDER 05", "LIST", "QUIT"],
    garbage=["ORDER 5\xe9", "STATUS ORD0001\xff"]))
