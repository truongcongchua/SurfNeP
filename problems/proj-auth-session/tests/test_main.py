# Thư viện: judge/runner/suite_proj.py. Server: ./server <cổng> <max_clients> <hold_seconds> <log_file>
import re
import threading
import time

from njlib import WA, Fail, args, group, sample, timeout
from suite_proj import HEX32, INT, PC, REST, connect, hello, near_now

PW = "MatKhau123"
ADMIN_PW = "Admin@12345"
KICKED = "KICKED"


def reg(c, user, email=None, pw=PW, phone="", code=100):
    email = email if email is not None else f"{user.lower()}@example.com"
    return c.call("REGISTER", user, email, pw, phone, code=code, want=[INT] if code == 100 else None)


def login(c, user, pw=PW):
    """LOGIN thành công: trả (user id, token)."""
    f = c.call("LOGIN", user, pw, want=[INT, user, "0", HEX32])
    return f[0], f[3]


def account(ctx, user, name=None, pw=PW):
    """Kết nối mới + đăng ký + đăng nhập: trả (PC, token)."""
    c = hello(ctx, name or user)
    reg(c, user, pw=pw)
    uid, token = login(c, user, pw)
    return c, token


def kicked(c):
    """Kết nối này phải nhận PUSH|SESSION|KICKED|... rồi bị server đóng."""
    c.expect_push("SESSION", KICKED, REST)
    c.expect_closed()


# ---------------------------------------------------------------- mẫu
@sample
def test_example(ctx):
    """Ví dụ trong đề: đăng ký, đăng nhập, PING, đăng xuất, token cũ hết hiệu lực"""
    c = hello(ctx, "A")
    c.call("REGISTER", "hien01", "hien@example.com", "matkhau123", "", want=["2"])
    f = c.call("LOGIN", "hien01", "matkhau123", want=["2", "hien01", "0", HEX32])
    token = f[3]
    c.call("PING", want=[near_now])
    c.call("LOGOUT")
    c.call("PING", want=[near_now])
    d = hello(ctx, "B")
    d.call("RESUME", token, code=205)


@sample
def test_kicked(ctx):
    """Ví dụ trong đề: đăng nhập tài khoản đang mở ở nơi khác thì nơi cũ nhận PUSH|SESSION|KICKED rồi bị đóng"""
    a, token_a = account(ctx, "hien01", "A")
    b = hello(ctx, "B")
    uid, token_b = login(b, "hien01")
    kicked(a)
    if token_a == token_b:
        raise Fail(WA, "token của phiên mới phải khác token cũ")
    b.call("PING", want=[near_now])


# ---------------------------------------------------------------- cơ bản
@group("basic")
def test_register_ids_sequential(ctx):
    """REGISTER trả user id tăng dần: quản trị viên có sẵn là 1 nên người đầu tiên là 2"""
    c = hello(ctx)
    for i, user in enumerate(("hien01", "hien02", "hien03")):
        c.call("REGISTER", user, f"{user}@example.com", PW, "", want=[str(2 + i)])


@group("basic")
def test_login_response_fields(ctx):
    """LOGIN trả RES|id|100|OK|<user id>|<username>|<is admin>|<token 32 ký tự hex thường>"""
    c = hello(ctx)
    reg(c, "hien01")
    f = c.call("LOGIN", "hien01", PW, want=["2", "hien01", "0", HEX32])
    d = hello(ctx)
    d.call("LOGIN", "admin", ADMIN_PW, want=["1", "admin", "1", HEX32])


@group("basic")
def test_bad_credentials_same_code(ctx):
    """Sai mật khẩu, tên không tồn tại, tên sai định dạng đều nhận 203; không đổi trạng thái"""
    c = hello(ctx)
    reg(c, "hien01")
    for user, pw in (("hien01", "sai"), ("hien01", ""), ("nguoila", PW), ("ab", PW), ("hien_01", PW), ("HIEN01", PW), ("hien01 ", PW), ("", "")):
        c.call("LOGIN", user, pw, code=203)
    c.call("LOGOUT", code=305)
    login(c, "hien01")


@group("basic")
def test_logout_back_to_ready(ctx):
    """LOGOUT đưa kết nối về READY: đăng nhập lại (kể cả tài khoản khác) trên cùng kết nối; LOGOUT lần hai nhận 305"""
    c = hello(ctx)
    reg(c, "hien01")
    reg(c, "hien02")
    login(c, "hien01")
    c.call("LOGOUT")
    c.call("LOGOUT", code=305)
    login(c, "hien02")
    c.call("LOGOUT")
    login(c, "hien01")


@group("basic")
def test_state_codes(ctx):
    """Mã theo trạng thái: chưa HELLO → 304; READY mà cần đăng nhập → 305; đã đăng nhập mà gọi REGISTER/LOGIN/RESUME/HELLO → 307"""
    c = connect(ctx)
    c.call("REGISTER", "hien01", "a@b.vn", PW, "", code=304)
    c.call("LOGIN", "hien01", PW, code=304)
    c.call("RESUME", "x" * 32, code=304)
    c.call("LOGOUT", code=304)
    c.call("HELLO", "1", "judge", want=["1.0", near_now, "900"])
    c.call("LOGOUT", code=305)
    reg(c, "hien01")
    login(c, "hien01")
    c.call("REGISTER", "hien02", "b@b.vn", PW, "", code=307)
    c.call("LOGIN", "hien01", PW, code=307)
    c.call("RESUME", "x" * 32, code=307)
    c.call("HELLO", "1", "judge", code=307)
    c.call("PING", want=[near_now])


@group("basic")
def test_resume_after_disconnect(ctx):
    """Rớt kết nối (không LOGOUT) rồi RESUME bằng token ở kết nối mới: được token mới; token cũ hết hiệu lực"""
    a, token = account(ctx, "hien01", "A")
    a.close()
    time.sleep(0.15)
    b = hello(ctx, "B")
    f = b.call("RESUME", token, want=["2", "hien01", "0", HEX32])
    if f[3] == token:
        raise Fail(WA, "RESUME phải trả token mới khác token cũ")
    c = hello(ctx, "C")
    c.call("RESUME", token, code=205)
    b.call("PING", want=[near_now])
    b.close()
    time.sleep(0.1)
    d = hello(ctx, "D")
    d.call("RESUME", f[3], want=["2", "hien01", "0", HEX32])


@group("basic")
def test_resume_invalid_tokens(ctx):
    """Token sai (rỗng, ngắn, dài, chữ hoa, chưa từng có, sai một ký tự) nhận 205 và không đăng nhập"""
    a, token = account(ctx, "hien01", "A")
    c = hello(ctx, "C")
    flipped = token[:-1] + ("0" if token[-1] != "0" else "1")
    for bad in ("", "abc", token[:31], token + "0", token.upper() if token != token.upper() else token + "f", "0" * 32, flipped, " " + token):
        c.call("RESUME", bad, code=205)
    c.call("LOGOUT", code=305)
    a.call("PING", want=[near_now])   # token sai không được đá phiên đang mở


@group("basic")
def test_logout_invalidates_token(ctx):
    """LOGOUT hủy token: RESUME bằng token đó nhận 205"""
    a, token = account(ctx, "hien01", "A")
    a.call("LOGOUT")
    b = hello(ctx, "B")
    b.call("RESUME", token, code=205)


@group("basic")
def test_new_login_invalidates_old_token(ctx):
    """Đăng nhập lại (phiên mới) làm token cũ vô hiệu; token mới dùng được"""
    a, t1 = account(ctx, "hien01", "A")
    a.call("LOGOUT")
    uid, t2 = login(a, "hien01")
    if t1 == t2:
        raise Fail(WA, "mỗi lần LOGIN phải sinh token mới")
    b = hello(ctx, "B")
    b.call("RESUME", t1, code=205)
    b.call("RESUME", t2, want=["2", "hien01", "0", HEX32])
    kicked(a)


@group("basic")
def test_kick_on_second_login(ctx):
    """Đăng nhập tài khoản đang mở ở kết nối khác: kết nối cũ nhận PUSH|SESSION|KICKED rồi bị đóng; kết nối mới dùng bình thường"""
    a, ta = account(ctx, "hien01", "A")
    b = hello(ctx, "B")
    uid, tb = login(b, "hien01")
    kicked(a)
    b.call("PING", want=[near_now])
    c = hello(ctx, "C")
    c.call("RESUME", ta, code=205)   # token của phiên bị đá đã mất hiệu lực
    d = hello(ctx, "D")
    uid, td = login(d, "hien01")
    kicked(b)


@group("basic")
def test_kick_on_resume(ctx):
    """RESUME ở kết nối mới cũng đá phiên đang mở"""
    a, ta = account(ctx, "hien01", "A")
    b = hello(ctx, "B")
    f = b.call("RESUME", ta, want=["2", "hien01", "0", HEX32])
    kicked(a)
    b.call("PING", want=[near_now])


@group("basic")
def test_failed_login_does_not_kick(ctx):
    """Đăng nhập sai mật khẩu vào tài khoản đang mở không được đá phiên đang mở"""
    a, ta = account(ctx, "hien01", "A")
    b = hello(ctx, "B")
    b.call("LOGIN", "hien01", "sai-mat-khau", code=203)
    b.call("RESUME", "0" * 32, code=205)
    a.call("PING", want=[near_now])
    a.expect_silence(0.2)


@group("basic")
def test_different_accounts_independent(ctx):
    """Hai tài khoản khác nhau cùng đăng nhập: không ai bị đá"""
    a, _ = account(ctx, "hien01", "A")
    b, _ = account(ctx, "hien02", "B")
    a.call("PING", want=[near_now])
    b.call("PING", want=[near_now])
    a.expect_silence(0.15)
    b.expect_silence(0.15)


# ---------------------------------------------------------------- biên: giá trị
@group("edge")
def test_register_duplicates(ctx):
    """Trùng tên: 201; trùng email (không phân biệt hoa thường): 202; trùng cả hai: 201; tên chỉ khác chữ hoa là tên khác"""
    c = hello(ctx)
    reg(c, "hien01", "Hien@Example.com")
    c.call("REGISTER", "hien01", "khac@example.com", PW, "", code=201)
    c.call("REGISTER", "hien02", "hien@example.com", PW, "", code=202)
    c.call("REGISTER", "hien02", "HIEN@EXAMPLE.COM", PW, "", code=202)
    c.call("REGISTER", "hien01", "hien@example.com", PW, "", code=201)
    c.call("REGISTER", "Hien01", "khac@example.com", PW, "", want=["3"])
    c.call("REGISTER", "admin", "x@example.com", PW, "", code=201)


@group("edge")
def test_username_rules(ctx):
    """Tên đăng nhập 4–32 ký tự chỉ gồm chữ và số (đúng auth.c); sai nhận 200"""
    c = hello(ctx)
    for bad in ("abc", "a", "", "x" * 33, "hien_01", "hien 01", "hien-01", "hien.01", "Hà Nội01", "hien01!", "hien\t01"):
        c.call("REGISTER", bad, "e@example.com", PW, "", code=200)
    c.call("REGISTER", "abcd", "e1@example.com", PW, "", want=["2"])
    c.call("REGISTER", "x" * 32, "e2@example.com", PW, "", want=["3"])
    c.call("REGISTER", "A1b2", "e3@example.com", PW, "", want=["4"])
    c.call("REGISTER", "1234", "e4@example.com", PW, "", want=["5"])


@group("edge")
def test_email_rules(ctx):
    """Email: đúng một '@', có chữ trước '@', phần sau '@' có dấu '.' không ở đầu/cuối, không khoảng trắng, dưới 255 byte; sai nhận 200"""
    c = hello(ctx)
    bad = ["", "a", "ab", "a@b", "@b.vn", "a@", "a@@b.vn", "a@b@c.vn", "a@.vn", "a@b.", "a b@c.vn", "a@b .vn", "ab.vn", "a@b.vn\t", "x" * 250 + "@b.vn"]
    for k, e in enumerate(bad):
        c.call("REGISTER", f"user{k:03d}", e, PW, "", code=200)
    good = ["a@b.c", "A.B+tag@Mail.Example.com", "a@b.c.d", "ngu@yen.vn"]
    for k, e in enumerate(good):
        c.call("REGISTER", f"good{k:03d}", e, PW, "", want=[str(2 + k)])


@group("edge")
def test_phone_rules(ctx):
    """Điện thoại: rỗng, hoặc chỉ chữ số (có thể bắt đầu bằng '+'), tối đa 20 ký tự; sai nhận 200"""
    c = hello(ctx)
    for k, bad in enumerate(("abc", "12 34", "+", "1+2", "++84", "84-123", "1" * 21, "+" + "1" * 20, "0123456789a")):
        if bad == "+":
            continue
        c.call("REGISTER", f"user{k:03d}", f"u{k}@example.com", PW, bad, code=200)
    n = 2
    for k, good in enumerate(("", "0912345678", "+84912345678", "1" * 20, "+" + "1" * 19, "+")):
        c.call("REGISTER", f"good{k:03d}", f"g{k}@example.com", PW, good, want=[str(n)])
        n += 1


@group("edge")
def test_password_rules(ctx):
    """Mật khẩu: 8–128 ký tự in được (0x21–0x7E, không khoảng trắng); ngắn hơn 8 nhận 204; quá 128, có khoảng trắng hay ký tự ngoài ASCII nhận 200"""
    c = hello(ctx)
    for k, pw in enumerate(("", "1234567", "abc", "a" * 7)):
        c.call("REGISTER", f"short{k:02d}x", f"s{k}@example.com", pw, "", code=204)
    for k, pw in enumerate(("a" * 129, "mat khau 123", "matkhau 1", "Mật khẩu 1234", "tab\tmatkhau1", "a" * 200, "matkhau\x7f1", "pässwörd123")):
        c.call("REGISTER", f"bad{k:03d}x", f"b{k}@example.com", pw, "", code=200)
    n = 2
    for k, pw in enumerate(("12345678", "a" * 128, "!@#$%^&*()_+-=[]{}", "a|b%c12345", "~`;:'\"<>,.?/\\x")):
        c.call("REGISTER", f"ok{k:03d}xx", f"o{k}@example.com", pw, "", want=[str(n)])
        n += 1


@group("edge")
def test_password_with_special_chars_roundtrip(ctx):
    """Mật khẩu có '|' và '%' (được thoát khi gửi) lưu và so khớp đúng"""
    c = hello(ctx)
    pw = "p|w%7C%25|12"
    reg(c, "hien01", pw=pw)
    c.call("LOGIN", "hien01", "p|w|%25|12", code=203)
    login(c, "hien01", pw)


@group("edge")
def test_validation_order(ctx):
    """Thứ tự lỗi của REGISTER: định dạng (200) → mật khẩu ngắn (204) → trùng tên (201) → trùng email (202)"""
    c = hello(ctx)
    reg(c, "hien01", "hien@example.com")
    c.call("REGISTER", "ab", "bad", "1", "", code=200)
    c.call("REGISTER", "hien01", "hien@example.com", "1", "", code=204)
    c.call("REGISTER", "hien01", "hien@example.com", "a" * 129, "", code=200)
    c.call("REGISTER", "hien01", "khac@example.com", PW, "", code=201)
    c.call("REGISTER", "hien02", "hien@example.com", PW, "", code=202)
    c.call("REGISTER", "hien02", "hien@example.com", PW, "12x", code=200)


@group("edge")
def test_field_counts(ctx):
    """REGISTER phải 6 trường, LOGIN 4, RESUME 3, LOGOUT 2; kiểm tra sau trạng thái"""
    c = hello(ctx)
    c.call("REGISTER", "a", "b", "c", code=302)
    c.call("REGISTER", "hien01", "a@b.vn", PW, "", "x", code=302)
    c.call("LOGIN", "hien01", code=302)
    c.call("LOGIN", "a", "b", "c", code=302)
    c.call("RESUME", code=302)
    c.call("RESUME", "a", "b", code=302)
    reg(c, "hien01")
    login(c, "hien01")
    c.call("LOGOUT", "x", code=302)
    c.call("REGISTER", "a", code=307)   # trạng thái đi trước số trường
    c.call("LOGOUT")


@group("edge")
def test_admin_flag(ctx):
    """Tài khoản quản trị admin / Admin@12345 có is admin = 1; người đăng ký thường là 0"""
    c = hello(ctx)
    c.call("LOGIN", "admin", ADMIN_PW, want=["1", "admin", "1", HEX32])
    d = hello(ctx)
    reg(d, "hien01")
    d.call("LOGIN", "hien01", PW, want=["2", "hien01", "0", HEX32])
    e = hello(ctx)
    e.call("LOGIN", "admin", "admin", code=203)


@group("edge")
def test_quit_after_login_keeps_token(ctx):
    """QUIT hoặc đóng kết nối không hủy token (để RESUME sau khi rớt mạng); sau RESUME, token cũ mất"""
    a, ta = account(ctx, "hien01", "A")
    id = a.send("QUIT")
    a.expect(id, 100)
    a.expect_closed()
    time.sleep(0.1)
    b = hello(ctx, "B")
    f = b.call("RESUME", ta, want=["2", "hien01", "0", HEX32])
    c = hello(ctx, "C")
    c.call("RESUME", ta, code=205)
    c.call("RESUME", f[3], want=["2", "hien01", "0", HEX32])
    kicked(b)


@group("edge")
def test_login_after_disconnect_no_stale_kick(ctx):
    """Phiên cũ đã ngắt (không còn kết nối) thì đăng nhập lại không đá ai; không gửi dữ liệu vào fd đã được tái dùng"""
    a, _ = account(ctx, "hien01", "A")
    a.close()
    time.sleep(0.15)
    # kết nối mới (người ngoài cuộc) có thể nhận lại đúng fd và chỗ của A: không được bị đá nhầm
    bystander = hello(ctx, "bystander")
    b = hello(ctx, "B")
    login(b, "hien01")
    b.call("PING", want=[near_now])
    bystander.expect_silence(0.2)
    b.expect_silence(0.1)


# ---------------------------------------------------------------- đồng thời
@group("concurrency")
@timeout(20)
def test_race_same_account(ctx):
    """12 lần: hai client cùng lúc LOGIN cùng một tài khoản — đúng một phiên còn sống, phiên kia nhận KICKED rồi bị đóng"""
    seed, _t = account(ctx, "hien01", "seed")
    seed.call("LOGOUT")
    for rnd in range(12):
        pair = [hello(ctx, f"A{rnd}"), hello(ctx, f"B{rnd}")]
        barrier = threading.Barrier(2)

        def go(pc):
            barrier.wait()
            pc.send("LOGIN", "hien01", PW)

        ts = [threading.Thread(target=go, args=(pc,)) for pc in pair]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        alive, dead = [], []
        for pc in pair:
            lines = []
            while True:
                try:
                    lines.append(pc.read(0.2))
                except Fail:
                    break   # hết dữ liệu (im lặng) hoặc server đóng kết nối
            got_kick = any(l[0] == "PUSH" and l[1] == "SESSION" and l[2] == KICKED for l in lines)
            (dead if got_kick else alive).append(pc)
            if any(l[0] == "RES" and l[2] not in ("100",) for l in lines):
                raise Fail(WA, f"{pc.name}: LOGIN đồng thời nhận mã lỗi {lines!r}")
        if len(alive) != 1 or len(dead) != 1:
            raise Fail(WA, f"vòng {rnd}: phải có đúng một phiên bị đá và một phiên còn sống, thực tế còn sống {len(alive)}, bị đá {len(dead)}")
        dead[0].expect_closed(1.0)
        alive[0].call("PING", want=[near_now])
        alive[0].call("LOGOUT")
        alive[0].close()
        dead[0].close()


@group("concurrency")
@timeout(20)
def test_register_race_same_name(ctx):
    """10 client cùng lúc REGISTER cùng một tên: đúng một thành công (100), các client còn lại nhận 201"""
    cs = [hello(ctx, f"C{i}") for i in range(10)]
    results = []
    barrier = threading.Barrier(10)

    def go(pc, i):
        barrier.wait()
        id = pc.send("REGISTER", "hien01", f"e{i}@example.com", PW, "")
        f = pc.read(3.0)
        results.append(int(f[2]))

    ts = [threading.Thread(target=go, args=(pc, i)) for i, pc in enumerate(cs)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    if sorted(results) != [100] + [201] * 9:
        raise Fail(WA, f"kết quả {sorted(results)}, mong đợi một 100 và chín 201")


@group("concurrency")
@timeout(20)
def test_register_race_same_email(ctx):
    """10 client cùng lúc REGISTER khác tên nhưng cùng email: đúng một thành công, còn lại 202"""
    cs = [hello(ctx, f"C{i}") for i in range(10)]
    results = []
    barrier = threading.Barrier(10)

    def go(pc, i):
        barrier.wait()
        pc.send("REGISTER", f"user{i:03d}", "chung@example.com", PW, "")
        results.append(int(pc.read(3.0)[2]))

    ts = [threading.Thread(target=go, args=(pc, i)) for i, pc in enumerate(cs)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    if sorted(results) != [100] + [202] * 9:
        raise Fail(WA, f"kết quả {sorted(results)}, mong đợi một 100 và chín 202")


@group("concurrency")
@timeout(20)
def test_parallel_registrations_unique_ids(ctx):
    """30 client cùng lúc đăng ký 30 tài khoản khác nhau: mọi user id khác nhau, liên tiếp từ 2 đến 31; ai cũng đăng nhập được"""
    cs = [hello(ctx, f"C{i}") for i in range(30)]
    ids = {}
    barrier = threading.Barrier(30)

    def go(pc, i):
        barrier.wait()
        pc.send("REGISTER", f"user{i:03d}", f"u{i}@example.com", PW, "")
        f = pc.read(3.0)
        ids[i] = int(f[4]) if f[2] == "100" else -1

    ts = [threading.Thread(target=go, args=(pc, i)) for i, pc in enumerate(cs)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    if sorted(ids.values()) != list(range(2, 32)):
        raise Fail(WA, f"user id nhận được {sorted(ids.values())}, mong đợi 2..31 mỗi số một lần")
    for i, pc in enumerate(cs):
        uid, _ = login(pc, f"user{i:03d}")
        if int(uid) != ids[i]:
            raise Fail(WA, "user id khi đăng nhập khác user id khi đăng ký")


@group("concurrency")
@timeout(30)
def test_many_logins_same_account(ctx):
    """32 client lần lượt đăng nhập cùng một tài khoản: 31 phiên đầu bị đá, chỉ phiên cuối sống; không client nào treo"""
    cs = []
    seed, _t = account(ctx, "hien01", "seed")
    seed.call("LOGOUT")
    for i in range(30):
        c = hello(ctx, f"C{i}")
        login(c, "hien01")
        cs.append(c)
    for c in cs[:-1]:
        kicked(c)
    cs[-1].call("PING", want=[near_now])


# ---------------------------------------------------------------- bền vững
@group("robust")
def test_kicked_client_keeps_sending(ctx):
    """Client bị đá vẫn gửi dồn lệnh và bỏ đi (RST): server không chết, phiên mới không bị ảnh hưởng"""
    a, _ = account(ctx, "hien01", "A")
    a.raw("PING|50\n" * 30)
    b = hello(ctx, "B")
    login(b, "hien01")
    a.c.reset()
    time.sleep(0.2)
    b.call("PING", want=[near_now])


@group("robust")
def test_kick_while_old_client_is_gone(ctx):
    """Client cũ đã RST trước khi bị đá: lần đăng nhập mới vẫn thành công, server không chết vì SIGPIPE"""
    for k in range(10):
        a, _ = account(ctx, f"hien{k:02d}", f"A{k}")
        a.c.reset()
        time.sleep(0.05)
        b = hello(ctx, f"B{k}")
        login(b, f"hien{k:02d}")
        b.call("PING", want=[near_now])
        b.close()
    ctx.expect_alive()


@group("robust")
def test_tokens_unique_and_hex(ctx):
    """200 lần đăng nhập/đăng xuất cho token khác nhau, 32 ký tự hex thường"""
    c = hello(ctx)
    reg(c, "hien01")
    seen = set()
    for _ in range(200):
        uid, t = login(c, "hien01")
        if t in seen:
            raise Fail(WA, "token bị trùng")
        seen.add(t)
        c.call("LOGOUT")


@group("robust")
@timeout(25)
def test_no_fd_leak_with_sessions(ctx):
    """300 lượt kết nối, đăng nhập, rồi ngắt (QUIT, đóng, RST); bài nộp chỉ có 256 file descriptor"""
    c0 = hello(ctx)
    reg(c0, "hien01")
    c0.close()
    for i in range(300):
        c = hello(ctx, f"c{i}")
        login(c, "hien01")
        if i % 3 == 0:
            c.send("QUIT")
            c.read()
            c.expect_closed()
        elif i % 3 == 1:
            c.close()
        else:
            c.c.reset()
        if i % 40 == 39:
            time.sleep(0.1)
    d = hello(ctx)
    login(d, "hien01")


@group("robust")
def test_percent_in_username_and_token(ctx):
    """% hỏng trong REGISTER/LOGIN/RESUME nhận RES|0|300; không làm hỏng phiên"""
    c = hello(ctx)
    reg(c, "hien01")
    for line in ("LOGIN|2|hien%zz|x\n", "REGISTER|3|a|b|%|\n", "RESUME|4|%0\n"):
        c.raw(line)
        c.expect("0", 300)
    login(c, "hien01")


# ---------------------------------------------------------------- mô hình ngẫu nhiên
def py_valid_username(u):
    return 4 <= len(u) <= 32 and u.isascii() and u.isalnum()


def py_valid_email(e):
    if not (3 <= len(e) < 255) or e.count("@") != 1 or e.startswith("@") or any(ch.isspace() for ch in e):
        return False
    after = e.split("@")[1]
    return "." in after and not after.startswith(".") and not after.endswith(".")


def py_valid_phone(p):
    return len(p) <= 20 and all(ch.isdigit() and ch.isascii() or (i == 0 and ch == "+") for i, ch in enumerate(p))


class Model:
    def __init__(self):
        self.acc = {"admin": {"email": "admin@example.com", "pw": ADMIN_PW, "admin": True, "uid": 1, "token": None, "valid": False, "owner": None}}
        self.next_uid = 2

    def register_code(self, user, email, pw, phone):
        if not (py_valid_username(user) and py_valid_email(email) and py_valid_phone(phone)):
            return 200
        if len(pw) > 128 or not all(0x21 <= ord(ch) <= 0x7E for ch in pw):
            return 200
        if len(pw) < 8:
            return 204
        if user in self.acc:
            return 201
        if any(a["email"] == email.lower() for a in self.acc.values()):
            return 202
        return 100


@group("robust")
@timeout(25)
def test_random_operations_vs_model(ctx):
    """800 thao tác ngẫu nhiên (đăng ký, đăng nhập, đăng xuất, RESUME, đá phiên) trên 4 kết nối, so với mô hình"""
    rng = ctx.rng
    m = Model()
    names = ["hien01", "hien02", "hien03", "admin", "nguoi04"]
    pws = {"hien01": PW, "hien02": PW, "hien03": PW, "admin": ADMIN_PW, "nguoi04": PW}
    conns = [{"pc": hello(ctx, f"C{i}"), "user": None} for i in range(4)]
    for step in range(800):
        i = rng.randrange(4)
        cn = conns[i]
        pc = cn["pc"]
        op = rng.choice(["register", "login", "login", "login", "logout", "resume", "ping", "badlogin", "register_bad"])
        if op == "register":
            user = rng.choice(names)
            email = f"{user}@example.com" if rng.random() < 0.7 else f"{rng.choice(names)}@Example.com"
            pw = pws[user] if rng.random() < 0.9 else "short"
            code = m.register_code(user, email, pw, "")
            state_code = 307 if cn["user"] else 100
            if cn["user"]:
                pc.call("REGISTER", user, email, pw, "", code=307)
                continue
            f = pc.call("REGISTER", user, email, pw, "", code=code, want=[str(m.next_uid)] if code == 100 else None)
            if code == 100:
                m.acc[user] = {"email": email.lower(), "pw": pw, "admin": False, "uid": m.next_uid, "token": None, "valid": False, "owner": None}
                m.next_uid += 1
        elif op in ("login", "badlogin"):
            user = rng.choice(names)
            pw = pws[user] if op == "login" else "sai-mat-khau"
            if cn["user"]:
                pc.call("LOGIN", user, pw, code=307)
                continue
            a = m.acc.get(user)
            if a is None or a["pw"] != pw:
                pc.call("LOGIN", user, pw, code=203)
                continue
            f = pc.call("LOGIN", user, pw, want=[str(a["uid"]), user, "1" if a["admin"] else "0", HEX32])
            old = a["owner"]
            if old is not None and old is not cn:
                kicked(old["pc"])
                old["user"] = None
                old["pc"] = hello(ctx, f"C{conns.index(old)}'")
            a.update(token=f[3], valid=True, owner=cn)
            cn["user"] = user
        elif op == "logout":
            if cn["user"] is None:
                pc.call("LOGOUT", code=305)
                continue
            pc.call("LOGOUT")
            a = m.acc[cn["user"]]
            a.update(valid=False, owner=None)
            cn["user"] = None
        elif op == "resume":
            if cn["user"]:
                pc.call("RESUME", "0" * 32, code=307)
                continue
            cands = [(u, a) for u, a in m.acc.items() if a["valid"]]
            if cands and rng.random() < 0.7:
                user, a = rng.choice(cands)
                f = pc.call("RESUME", a["token"], want=[str(a["uid"]), user, "1" if a["admin"] else "0", HEX32])
                old = a["owner"]
                if old is not None and old is not cn:
                    kicked(old["pc"])
                    old["user"] = None
                    old["pc"] = hello(ctx, f"C{conns.index(old)}'")
                a.update(token=f[3], valid=True, owner=cn)
                cn["user"] = user
            else:
                pc.call("RESUME", "f" * 32, code=205)
        elif op == "ping":
            pc.call("PING", want=[near_now])
        else:
            pc.call("REGISTER", "ab", "x", "y", "", code=307 if cn["user"] else 200)
