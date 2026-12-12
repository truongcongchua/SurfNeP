# Thiết kế: docs/TEST-DESIGN.md. Mô hình: judge/runner/suite_kick.py; phần chung: judge/runner/suite_exam.py.
import time

from njlib import WA, Fail, cases, group, sample, timeout
import suite_kick as K
from suite_exam import Io, ask, exam_server_suite, expect_reply

IO = Io(greet=None, busy_reply=K.BUSY, ping=K.PING)
hello = IO.hello
NOT_LOGGED = K.NOT_LOGGED
KICKED = K.KICKED


def login(ctx, user="user01", name=None):
    c = hello(ctx, name or user)
    ask(c, f"LOGIN {user} {K.PASSWORD}", "200 OK")
    return c


def script(ctx, cmds, **kw):
    return IO.check_script(ctx, K.Model, cmds, **kw)


def kicked(c):
    """Kết nối này phải nhận đúng dòng KICKED rồi bị server đóng."""
    c.expect_line(KICKED, 1.5)
    c.expect_closed(timeout=1.5)


def alive(c, user):
    ask(c, "WHOAMI", f"200 OK {user}")


@sample
def test_example(ctx):
    """Ví dụ trong đề: đăng nhập user01 ở nơi mới thì nơi cũ bị đẩy ra; tin SAY tới đúng người còn lại"""
    a = login(ctx, "user01", "A")
    c = login(ctx, "user02", "C")
    b = hello(ctx, "B")
    ask(b, "LOGIN user01 123456", "200 OK")
    kicked(a)
    alive(b, "user01")
    ask(b, "SAY hello everyone", "200 OK 1")
    c.expect_line("200 OK MSG user01 hello everyone")
    ask(c, "SAY hi back", "200 OK 1")
    b.expect_line("200 OK MSG user02 hi back")
    ask(b, "QUIT", "200 OK")
    b.expect_closed()


@sample
def test_each_error_code(ctx):
    """Mỗi mã lỗi một lần"""
    a, b = hello(ctx, "A"), hello(ctx, "B")
    ask(a, "HELLO", "400 BAD_REQUEST")
    ask(a, "WHOAMI", NOT_LOGGED)
    ask(a, "SAY hi", NOT_LOGGED)
    ask(a, "SAY", "400 BAD_REQUEST")
    ask(a, "LOGIN user01 sai", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(a, "LOGIN user01 123456", "200 OK")
    ask(a, "LOGIN user02 123456", "409 CONFLICT ALREADY_LOGGED_IN")
    ask(b, "LOGIN user01 123456", "200 OK")
    kicked(a)


@group("basic")
def test_silent_until_first_command(ctx):
    """Server không gửi gì khi client mới kết nối (không có lời chào)"""
    c = ctx.connect(name="im lang")
    c.expect_silence(0.4)
    ask(c, "WHOAMI", NOT_LOGGED)


@group("basic")
def test_whoami(ctx):
    """WHOAMI trả tên tài khoản đang đăng nhập trên kết nối này"""
    a, b = login(ctx, "user05"), login(ctx, "user17")
    alive(a, "user05")
    alive(b, "user17")
    ask(hello(ctx, "C"), "WHOAMI", NOT_LOGGED)


@group("basic")
def test_login_kicks_old_session(ctx):
    """Đăng nhập cùng tài khoản ở kết nối khác: kết nối cũ nhận 409 CONFLICT KICKED rồi bị đóng; kết nối mới dùng được"""
    a = login(ctx, "user01", "cu")
    b = hello(ctx, "moi")
    ask(b, "LOGIN user01 123456", "200 OK")
    kicked(a)
    alive(b, "user01")
    ask(b, "SAY ping", "200 OK 0")


@group("basic")
def test_kicked_close_does_not_log_out_new_session(ctx):
    """Việc đóng kết nối cũ không được gỡ phiên của kết nối mới: tài khoản vẫn thuộc về kết nối mới, người khác vẫn thấy nó"""
    a = login(ctx, "user01", "cu")
    b = hello(ctx, "moi")
    ask(b, "LOGIN user01 123456", "200 OK")
    kicked(a)
    time.sleep(0.15)
    alive(b, "user01")
    c = login(ctx, "user02", "C")
    ask(c, "SAY ai do?", "200 OK 1")
    b.expect_line("200 OK MSG user02 ai do?")
    ask(b, "SAY toi day", "200 OK 1")
    c.expect_line("200 OK MSG user01 toi day")
    d = hello(ctx, "D")
    ask(d, "LOGIN user01 123456", "200 OK")  # lần đẩy thứ hai: chủ phiên hiện tại là b
    kicked(b)
    alive(d, "user01")


@group("basic")
def test_kick_chain(ctx):
    """Chuỗi A -> B -> C -> D đăng nhập cùng tài khoản: mỗi kết nối bị đẩy ra đúng một lần, chỉ kết nối cuối còn sống"""
    cs = [hello(ctx, f"c{i}") for i in range(4)]
    for i, c in enumerate(cs):
        ask(c, "LOGIN user09 123456", "200 OK")
        if i:
            kicked(cs[i - 1])
    alive(cs[3], "user09")


@group("basic")
def test_already_logged_in_never_kicks(ctx):
    """Kết nối đã đăng nhập mà LOGIN lại (cùng hay khác tài khoản): ALREADY_LOGGED_IN và KHÔNG đẩy ai ra"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "LOGIN user02 123456", "409 CONFLICT ALREADY_LOGGED_IN")
    ask(a, "LOGIN user01 123456", "409 CONFLICT ALREADY_LOGGED_IN")
    ask(b, "LOGIN user01 123456", "409 CONFLICT ALREADY_LOGGED_IN")
    alive(a, "user01")
    alive(b, "user02")
    ask(a, "SAY còn đủ cả hai", "200 OK 1")
    b.expect_line("200 OK MSG user01 còn đủ cả hai")


@group("basic")
def test_bad_credentials_never_kick(ctx):
    """LOGIN sai mật khẩu / sai tên: 401 và KHÔNG đẩy chủ phiên hiện tại ra"""
    a, b = login(ctx, "user01"), hello(ctx, "B")
    ask(b, "LOGIN user01 12345", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(b, "LOGIN user01 1234567", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(b, "LOGIN user33 123456", "401 UNAUTHORIZED BAD_CREDENTIALS")
    alive(a, "user01")
    a.expect_silence(0.2)


@group("basic")
def test_quit_frees_account(ctx):
    """QUIT trả tài khoản: đăng nhập lại ở kết nối khác thành công mà không có ai bị đẩy"""
    a = login(ctx, "user07")
    ask(a, "QUIT", "200 OK")
    a.expect_closed()
    time.sleep(0.1)
    b = login(ctx, "user07")
    alive(b, "user07")
    b.expect_silence(0.2)


@group("basic")
def test_say_basic(ctx):
    """SAY gửi cho mọi kết nối KHÁC đang đăng nhập; người gửi nhận số người nhận; kết nối chưa đăng nhập không nhận"""
    a, b, c = login(ctx, "user01"), login(ctx, "user02"), login(ctx, "user03")
    anon = hello(ctx, "anon")
    ask(a, "SAY xin chao", "200 OK 2")
    b.expect_line("200 OK MSG user01 xin chao")
    c.expect_line("200 OK MSG user01 xin chao")
    ask(c, "SAY toi la c", "200 OK 2")
    a.expect_line("200 OK MSG user03 toi la c")
    b.expect_line("200 OK MSG user03 toi la c")
    anon.expect_silence(0.2)
    a.expect_silence(0.1)


@group("basic")
def test_say_alone_and_check_order(ctx):
    """SAY khi không còn ai: 200 OK 0; 400 (nội dung rỗng / dài quá) thắng 401 NOT_LOGGED_IN"""
    anon = hello(ctx, "anon")
    ask(anon, "SAY", "400 BAD_REQUEST")
    ask(anon, "SAY ", "400 BAD_REQUEST")
    ask(anon, "SAY " + "x" * 201, "400 BAD_REQUEST")
    ask(anon, "SAY x", NOT_LOGGED)
    a = login(ctx, "user01")
    ask(a, "SAY nobody here", "200 OK 0")
    ask(a, "SAY", "400 BAD_REQUEST")


@group("basic")
def test_say_text_is_verbatim(ctx):
    """Nội dung SAY là phần còn lại của dòng sau 'SAY ' đúng nguyên văn: dấu cách ở đầu/cuối/giữa, ký tự lạ, tiếng Việt, 200 byte"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    texts = ["hello", "two  spaces  inside", " leading", "  two leading", "trailing ", "a|b%c&d=e", "tiếng Việt có dấu", "SAY SAY", "LOGIN user01 123456",
             "x" * 200, "!@#$%^&*()_+-={}[]:;'\"<>,.?/~`", "\\n literal", "tab\there"]
    for t in texts:
        ask(a, "SAY " + t, "200 OK 1")
        b.expect_line(f"200 OK MSG user01 {t}")


@group("basic")
def test_say_not_a_command_lookalikes(ctx):
    """Những dòng không phải 'SAY <nội dung>' là lệnh sai (400), không gửi gì cho ai"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    for line in ["SAYX hi", "say hi", "Say hi", "SAY\thi", "SAYING hello", " SAY hi", "SA", "S AY hi"]:
        ask(a, line, "400 BAD_REQUEST")
    b.expect_silence(0.3)


@group("basic")
def test_say_order_preserved(ctx):
    """60 lệnh SAY dồn trong một lần gửi: người nhận thấy đúng thứ tự, người gửi nhận đủ phản hồi"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    a.send("".join(f"SAY tin {i}\n" for i in range(60)))
    for i in range(60):
        a.expect_line("200 OK 1")
        b.expect_line(f"200 OK MSG user01 tin {i}")


@group("basic")
def test_say_not_sent_to_kicked_or_quit(ctx):
    """Kết nối đã bị đẩy ra hoặc đã QUIT không còn là người nhận; kết nối mới thay chỗ thì nhận"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    d = login(ctx, "user04")
    ask(d, "QUIT", "200 OK")
    d.expect_closed()
    e = hello(ctx, "E")
    ask(e, "LOGIN user01 123456", "200 OK")
    kicked(a)
    time.sleep(0.1)
    ask(b, "SAY ai con o day", "200 OK 1")
    e.expect_line("200 OK MSG user02 ai con o day")


@group("basic")
def test_kick_frees_a_connection_slot(ctx):
    """Có đủ 32 kết nối: kết nối thứ 32 vẫn đăng nhập và đẩy được kết nối cũ; sau đó có chỗ cho một kết nối mới, kết nối thứ 33 nhận SERVER_BUSY"""
    first = login(ctx, "user01", "first")
    cs = [hello(ctx, f"c{i}") for i in range(30)]
    last = hello(ctx, "last")  # kết nối thứ 32
    IO.busy(ctx, "busy1")
    ask(last, "LOGIN user01 123456", "200 OK")
    kicked(first)
    time.sleep(0.15)
    extra = hello(ctx, "extra")
    IO.busy(ctx, "busy2")
    ask(extra, "WHOAMI", NOT_LOGGED)
    alive(last, "user01")
    ask(cs[5], "WHOAMI", NOT_LOGGED)


# ------------------------------ biên ------------------------------

@group("edge")
@cases("user01", "user09", "user10", "user19", "user32", title="LOGIN {0}: hợp lệ")
def test_valid_users(ctx, user):
    c = hello(ctx)
    ask(c, f"LOGIN {user} 123456", "200 OK")
    alive(c, user)


@group("edge")
@cases("user00 123456", "user33 123456", "user1 123456", "user001 123456", "User01 123456", "USER01 123456", "user01x 123456", "xuser01 123456",
       "admin 123456", "user01 12345", "user01 1234567", "user01 123456x", "user01 000000", "user0a 123456", "user-1 123456", title="LOGIN {0}: 401")
def test_invalid_logins(ctx, cred):
    c = hello(ctx)
    ask(c, f"LOGIN {cred}", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(c, "WHOAMI", NOT_LOGGED)


@group("edge")
@cases("x", "x" * 199, "x" * 200, " x", "x ", "  ", "ab cd", "\xe9", "é" * 100, title="SAY độ dài {0!r:.12}: hợp lệ")
def test_say_valid_lengths(ctx, text):
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "SAY " + text, "200 OK 1")
    b.expect_line(f"200 OK MSG user01 {text}")


@group("edge")
@cases("x" * 201, "x" * 300, "x" * 900, "é" * 101, " " * 201, title="SAY độ dài {0!r:.12}: quá 200 byte")
def test_say_too_long(ctx, text):
    a, b = login(ctx, "user01"), login(ctx, "user02")
    ask(a, "SAY " + text, "400 BAD_REQUEST")
    b.expect_silence(0.2)
    ask(a, "SAY ok", "200 OK 1")
    b.expect_line("200 OK MSG user01 ok")


@group("edge")
def test_token_counts_and_case(ctx):
    """Sai số thành phần, sai hoa thường, lệnh lạ: 400"""
    script(ctx, ["LOGIN", "LOGIN user01", "LOGIN user01 123456 x", "login user01 123456", "LOGIN user01 123456", "WHOAMI x", "whoami", "Whoami", "SAY", "SAY ",
                 "say hi", "QUIT now", "quit", "LOGOUT", "KICK user01", "LISTX", "WHOAMI", "SAY ok"], pipelined=True)


@group("edge")
def test_blank_and_garbage_lines(ctx):
    """Dòng trống và dòng rác khi chưa/đã đăng nhập: 400"""
    script(ctx, ["", " ", "\t", "WHOAMI\t", "LOGIN user01 123456", "", "SAY  hai dau cach", "WHOAMI ", " WHOAMI", "WHOAMI"], pipelined=True)


@group("edge")
def test_long_line(ctx):
    """Dòng rất dài (900 byte) là 400 và không làm hỏng các lệnh sau"""
    c = login(ctx)
    ask(c, "LOGIN " + "u" * 900 + " 123456", "401 UNAUTHORIZED BAD_CREDENTIALS")
    ask(c, "SAY " + "z" * 900, "400 BAD_REQUEST")
    ask(c, "WHOAMI " + "z" * 900, "400 BAD_REQUEST")
    alive(c, "user01")


@group("edge")
def test_long_line_in_pieces(ctx):
    """Lệnh dài ~900 byte đến thành nhiều mảnh cách nhau: ghép đúng rồi mới trả lời"""
    c = login(ctx)
    line = "SAY " + "q" * 890
    c.send(line[:300])
    time.sleep(0.15)
    c.send(line[300:700])
    time.sleep(0.15)
    c.expect_silence(0.1)
    c.send(line[700:] + chr(10))
    c.expect_line("400 BAD_REQUEST")
    alive(c, "user01")


# ------------------------------ ngắt kết nối ------------------------------

@group("robust")
def test_reset_then_login_from_new_connection(ctx):
    """Chủ phiên mất kết nối đột ngột (RST): đăng nhập lại ở kết nối khác thành công, không ai bị đẩy"""
    a = login(ctx, "user01")
    a.reset()
    time.sleep(0.25)
    b = login(ctx, "user01", "moi")
    alive(b, "user01")
    b.expect_silence(0.2)


@group("robust")
def test_close_then_login_from_new_connection(ctx):
    """Chủ phiên đóng kết nối mà không QUIT: tài khoản được trả"""
    a = login(ctx, "user01")
    a.close()
    time.sleep(0.25)
    b = login(ctx, "user01", "moi")
    alive(b, "user01")


@group("robust")
def test_kick_while_old_is_sending_half_a_line(ctx):
    """Kết nối cũ đang gửi dở một dòng thì bị đẩy ra: vẫn nhận KICKED rồi bị đóng; server không treo, không xử lý nửa dòng đó"""
    a = login(ctx, "user01", "cu")
    a.send("SAY nua dong chua xong")
    time.sleep(0.2)  # để server đọc hết phần đã gửi (đóng socket còn dữ liệu chưa đọc sẽ gửi RST)
    b = hello(ctx, "moi")
    ask(b, "LOGIN user01 123456", "200 OK")
    kicked(a)
    c = login(ctx, "user02")
    ask(c, "SAY ok", "200 OK 1")
    b.expect_line("200 OK MSG user02 ok")


@group("robust")
def test_kicked_connection_reset_afterwards(ctx):
    """Kết nối bị đẩy ra rồi client reset: không ảnh hưởng phiên mới"""
    a = login(ctx, "user01", "cu")
    b = hello(ctx, "moi")
    ask(b, "LOGIN user01 123456", "200 OK")
    a.reset()
    time.sleep(0.2)
    alive(b, "user01")
    c = login(ctx, "user02")
    ask(c, "SAY ok", "200 OK 1")
    b.expect_line("200 OK MSG user02 ok")


@group("robust")
def test_half_close_still_gets_replies(ctx):
    """Client gửi SAY rồi đóng chiều gửi: vẫn nhận phản hồi, sau đó server đóng và trả tài khoản"""
    a, b = login(ctx, "user01"), login(ctx, "user02")
    a.send("SAY goi roi di\nWHOAMI\n")
    a.shutdown_write()
    a.expect_line("200 OK 1")
    a.expect_line("200 OK user01")
    a.expect_closed()
    b.expect_line("200 OK MSG user01 goi roi di")
    time.sleep(0.2)
    c = login(ctx, "user01", "lai")
    alive(c, "user01")


@group("robust")
@timeout(20)
def test_kick_churn_no_fd_leak(ctx):
    """250 lần đẩy qua lại giữa hai kết nối luân phiên (bài nộp chỉ có 256 fd): không rò fd, luôn đúng một phiên sống"""
    cur = login(ctx, "user01", "c0")
    for i in range(1, 251):
        nxt = hello(ctx, f"c{i}")
        ask(nxt, "LOGIN user01 123456", "200 OK")
        kicked(cur)
        cur = nxt
    alive(cur, "user01")


# ------------------------------ đồng thời ------------------------------

def replace_closed(ctx, slots, models, i):
    time.sleep(0.02)
    slots[i] = hello(ctx, f"n{i}")
    models[i] = {}


def lockstep(ctx, rng, n_slots, steps):
    m = K.Model()
    slots = [hello(ctx, f"C{i}") for i in range(n_slots)]
    models = [{} for _ in slots]
    for _ in range(steps):
        i = rng.randrange(n_slots)
        line = K.random_line(rng)
        slots[i].send_line(line)
        want, quit_ = m.run(models[i], line)
        expect_reply(slots[i], line, want, 1.5)
        gone = []
        for j in range(n_slots):
            box = models[j].get("inbox", [])
            for x in box:
                try:
                    slots[j].expect_line(x, 1.5)
                except Fail as f:
                    raise Fail(f.verdict, f"{slots[j].name}: sau lệnh {line!r} của {slots[i].name}, cần nhận {x!r}: {f.message}")
            box.clear()
            if models[j].get("closed") and j != i:
                slots[j].expect_closed(timeout=1.5)
                gone.append(j)
        if quit_:
            slots[i].expect_closed(timeout=1.5)
            gone.append(i)
        for j in gone:
            replace_closed(ctx, slots, models, j)


@group("concurrency")
@timeout(20)
def test_multi_client_random_vs_model(ctx):
    """8 client (cùng tranh vài tài khoản) gửi 700 lệnh LOGIN / SAY / WHOAMI / QUIT xen kẽ; so cả phản hồi lẫn tin KICKED / MSG của từng kết nối với mô hình"""
    lockstep(ctx, ctx.rng, 8, 700)


@group("stress")
@timeout(30)
def test_many_clients_lockstep_vs_model(ctx):
    """31 client xen kẽ 1500 lệnh (từng lệnh một), so với mô hình kể cả tin đẩy"""
    lockstep(ctx, ctx.rng, 31, 1500)


@group("concurrency")
@timeout(20)
def test_race_same_account_login_kicks_all_but_one(ctx):
    """32 kết nối cùng LOGIN một tài khoản: mọi LOGIN đều thành công, nhưng cuối cùng đúng một kết nối còn sống, 31 kết nối khác nhận KICKED rồi bị đóng"""
    for user in ("user05", "user32"):
        cs = [hello(ctx, f"c{i}") for i in range(32)]
        for c in cs:
            c.send_line(f"LOGIN {user} 123456")
        survivors = []
        for c in cs:
            c.expect_line("200 OK", 3)
        for c in cs:
            try:
                c.expect_line(KICKED, 1.0)
                c.expect_closed(timeout=1.5)
            except Fail:
                survivors.append(c)
        if len(survivors) != 1:
            raise Fail(WA, f"LOGIN {user} đồng thời: phải còn đúng một kết nối sống, còn {len(survivors)}")
        alive(survivors[0], user)
        ask(survivors[0], "QUIT", "200 OK")
        for c in cs:
            c.close()
        time.sleep(0.25)


@group("concurrency")
@timeout(25)
def test_kicks_during_say_storm(ctx):
    """17 client SAY dồn dập trong lúc 3 tài khoản khác (đang im lặng) bị đăng nhập lại ở nơi mới: server không treo; mọi phản hồi SAY hợp lệ; ba kết nối cũ nhận KICKED rồi bị đóng; ba kết nối mới còn sống"""
    storm = [login(ctx, f"user{i:02d}", f"s{i}") for i in range(1, 18)]
    victims = {u: login(ctx, f"user{u:02d}", f"v{u}") for u in (18, 19, 20)}
    for c in storm:
        c.send("".join(f"SAY m{i}\n" for i in range(40)))
    kickers = {}
    for u in victims:
        e = hello(ctx, f"e{u}")
        e.send_line(f"LOGIN user{u:02d} 123456")
        kickers[u] = e
    for c in storm:
        n_ok = 0
        while n_ok < 40:
            g = c.recv_line(4)
            if g.startswith("200 OK MSG "):
                continue
            if g.startswith("200 OK ") and g[7:].isdigit() and 0 <= int(g[7:]) <= 32:
                n_ok += 1
                continue
            raise Fail(WA, f"{c.name}: phản hồi lạ {g!r}")
    for u, v in victims.items():
        while True:
            g = v.recv_line(4)
            if g == KICKED:
                break
            if not g.startswith("200 OK MSG "):
                raise Fail(WA, f"v{u}: nhận {g!r}, cần các tin MSG rồi KICKED")
        v.expect_closed(timeout=2)
    for u, e in kickers.items():
        while True:
            g = e.recv_line(4)
            if g == "200 OK":
                break
            if not g.startswith("200 OK MSG "):
                raise Fail(WA, f"e{u}: LOGIN nhận {g!r}")
        for _ in range(3000):
            e.send_line("WHOAMI")
            g = e.recv_line(3)
            if g == f"200 OK user{u:02d}":
                break
            if not g.startswith("200 OK MSG "):
                raise Fail(WA, f"e{u}: WHOAMI nhận {g!r}")
        else:
            raise Fail(WA, f"e{u} mất phiên sau khi đăng nhập")


_T = exam_server_suite(
    K.Model, K.random_line, ping=K.PING, login="LOGIN user01 123456", login2="LOGIN user02 123456", io=IO,
    script=["LOGIN user01 123456", "WHOAMI", "SAY xin chao", "SAY  hai cach", "LOGIN user02 123456", "WHOAMI x", "SAY", "QUIT"],
    garbage=["SAY \xe9 hi", "WHOAMI\xff"])
_T.pop("test_multi_client_random_vs_model")
_T.pop("test_many_clients_lockstep_vs_model")
globals().update(_T)
# Hai test nhiều client của bộ chung dùng mô hình một kết nối (không có tin đẩy); đã thay bằng bản có mô hình tin đẩy ở trên.
