# Thư viện: judge/runner/suite_proj.py. Server: ./server <cổng> <max_clients> <hold_seconds> <log_file>
import re
import threading
import time

from njlib import WA, Fail, args, group, sample, timeout
from suite_proj import PC, UNIX, connect, hello, near_now

LOG = "server.log"
TS = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d"
LINE = re.compile(rf"^({TS}) (.*)$")
MSG = re.compile(r"^fd=(\d+) (\d+\.\d+\.\d+\.\d+:\d+) (CONNECT|CLOSE|RECV|SEND)(?: (.*))?$")
SECRETS = ("MatKhau123", "SecretPw1", "tokentokentoken", "0123456789012", "9876543210987")


def port_of(pc):
    return pc.port


def read_log(ctx, name=LOG, wait=0.25):
    """Đọc file log: trả danh sách dict(ts, fd, peer, kind, text); mọi dòng sau dòng khởi động phải đúng khuôn."""
    time.sleep(wait)
    events = []
    for raw in ctx.read_file(name).split("\n"):
        if raw == "":
            continue
        m = LINE.match(raw)
        if not m:
            raise Fail(WA, f"dòng log không bắt đầu bằng giờ ISO 8601 (có độ lệch múi giờ): {raw!r}")
        mm = MSG.match(m.group(2))
        if mm:
            events.append({"ts": m.group(1), "fd": int(mm.group(1)), "peer": mm.group(2), "kind": mm.group(3), "text": mm.group(4) or ""})
        elif m.group(2).startswith("fd="):
            raise Fail(WA, f"dòng log mô tả kết nối nhưng sai khuôn 'fd=<fd> <ip>:<cổng> CONNECT|CLOSE|RECV|SEND ...': {raw!r}")
    return events


def mine(events, pc):
    peer = f"127.0.0.1:{port_of(pc)}"
    return [e for e in events if e["peer"] == peer]


def texts(events, kind):
    return [e["text"] for e in events if e["kind"] == kind]


def expect_text(events, kind, want, who=""):
    got = texts(events, kind)
    if want not in got:
        raise Fail(WA, f"log thiếu dòng {kind} {want!r} {who}; các dòng {kind} có: {got[:8]!r}")


def no_secret(ctx, secrets=SECRETS):
    log = ctx.read_file(LOG)
    for s in secrets:
        if s in log:
            raise Fail(WA, f"file log chứa dữ liệu nhạy cảm {s!r}")


# ---------------------------------------------------------------- mẫu
@sample
def test_example_log(ctx):
    """Ví dụ trong đề: HELLO, PING, QUIT để lại CONNECT, RECV/SEND từng dòng và CLOSE trong file log"""
    c = connect(ctx, "A")
    c.call("HELLO", "1", "cli-0.1", want=["1.0", near_now, "900"])
    c.call("PING", want=[near_now])
    id = c.send("QUIT")
    c.expect(id, 100)
    c.expect_closed()
    ev = mine(read_log(ctx), c)
    kinds = [e["kind"] for e in ev]
    if kinds != ["CONNECT", "RECV", "SEND", "RECV", "SEND", "RECV", "SEND", "CLOSE"]:
        raise Fail(WA, f"thứ tự sự kiện của kết nối là {kinds}, mong đợi CONNECT, 3 cặp RECV/SEND, CLOSE")
    if [e["text"] for e in ev if e["kind"] == "RECV"] != ["HELLO|1|1|cli-0.1", "PING|2", "QUIT|3"]:
        raise Fail(WA, "các dòng RECV không khớp các lệnh đã gửi")


@sample
def test_password_masked(ctx):
    """LOGIN dù server chưa hỗ trợ (trả 301) vẫn phải ghi mật khẩu thành ***"""
    c = hello(ctx, "A")
    c.call("LOGIN", "hien", "MatKhau123", code=301)
    ev = mine(read_log(ctx), c)
    expect_text(ev, "RECV", "LOGIN|2|hien|***")
    no_secret(ctx)


# ---------------------------------------------------------------- cơ bản
@group("basic")
def test_connect_close_and_peer(ctx):
    """CONNECT và CLOSE mang đúng ip:cổng của client; mọi dòng của một kết nối dùng chung một fd"""
    a, b = hello(ctx, "A"), hello(ctx, "B")
    a.close()
    time.sleep(0.2)
    b.call("PING", want=[near_now])
    ev = read_log(ctx)
    for pc in (a, b):
        mine_ = mine(ev, pc)
        if not mine_ or mine_[0]["kind"] != "CONNECT":
            raise Fail(WA, f"{pc.name}: dòng đầu của kết nối phải là CONNECT với ip:cổng của client")
        if len({e["fd"] for e in mine_}) != 1:
            raise Fail(WA, f"{pc.name}: các dòng log của một kết nối có fd khác nhau")
    if [e["kind"] for e in mine(ev, a)][-1] != "CLOSE":
        raise Fail(WA, "client đóng kết nối nhưng log không có dòng CLOSE")
    if {e["fd"] for e in mine(ev, a)} == {e["fd"] for e in mine(ev, b)}:
        raise Fail(WA, "hai kết nối đang mở dùng chung fd trong log")


@group("basic")
def test_recv_and_send_lines(ctx):
    """Mỗi yêu cầu một dòng RECV (dòng thô, không LF), mỗi phản hồi một dòng SEND, đúng thứ tự"""
    c = connect(ctx, "A")
    c.call("HELLO", "1", "cli", want=["1.0", near_now, "900"])
    c.call("PING", want=[near_now])
    c.call("FOO", code=301)
    c.call("PING", "x", code=302)
    ev = mine(read_log(ctx), c)
    recv = texts(ev, "RECV")
    if recv != ["HELLO|1|1|cli", "PING|2", "FOO|3", "PING|4|x"]:
        raise Fail(WA, f"dòng RECV: {recv!r}")
    send = texts(ev, "SEND")
    if len(send) != 4 or not send[0].startswith("RES|1|100|OK|1.0|") or not send[0].endswith("|900") or not re.fullmatch(r"RES\|2\|100\|PONG\|\d+", send[1]) \
            or not send[2].startswith("RES|3|301|") or not send[3].startswith("RES|4|302|"):
        raise Fail(WA, f"dòng SEND: {send!r}")
    seq = [e["kind"] for e in ev if e["kind"] in ("RECV", "SEND")]
    if seq != ["RECV", "SEND"] * 4:
        raise Fail(WA, f"RECV/SEND phải xen kẽ theo từng lệnh, nhưng là {seq}")


@group("basic")
def test_requests_masked(ctx):
    """REGISTER (trường 4), LOGIN (3), RESUME (2) bị che; các trường khác giữ nguyên"""
    c = hello(ctx, "A")
    c.call("REGISTER", "hien01", "a@b.vn", "SecretPw1", "", code=301)
    c.call("LOGIN", "hien01", "MatKhau123", code=301)
    c.call("RESUME", "tokentokentoken", code=301)
    ev = mine(read_log(ctx), c)
    for want in ("REGISTER|2|hien01|a@b.vn|***|", "LOGIN|3|hien01|***", "RESUME|4|***"):
        expect_text(ev, "RECV", want)
    no_secret(ctx)


@group("basic")
def test_book_documents_masked(ctx):
    """BOOK: số giấy tờ của mỗi hành khách (trường 9 + 5k) bị che"""
    c = hello(ctx, "A")
    fields = ["ECONOMY", "a@b.vn", "101", "", "3",
              "Nguyen A", "1990-01-01", "0123456789012", "12A", "",
              "Tran B", "", "9876543210987", "", "",
              "Le C", "2000-02-02", "", "", ""]
    c.call("BOOK", *fields, code=301)
    ev = mine(read_log(ctx), c)
    want = "BOOK|2|ECONOMY|a@b.vn|101||3|Nguyen A|1990-01-01|***|12A||Tran B||***|||Le C|2000-02-02|||"
    expect_text(ev, "RECV", want)
    no_secret(ctx)


@group("basic")
def test_unrelated_commands_untouched(ctx):
    """Lệnh không nằm trong bảng che được ghi nguyên văn"""
    c = hello(ctx, "A")
    c.call("SEARCH", "HAN", "SGN", "2026-12-20", "", "1", "ECONOMY", "PRICE", "", code=301)
    c.call("LOGOUT", code=301)
    ev = mine(read_log(ctx), c)
    expect_text(ev, "RECV", "SEARCH|2|HAN|SGN|2026-12-20||1|ECONOMY|PRICE|")
    expect_text(ev, "RECV", "LOGOUT|3")


# ---------------------------------------------------------------- biên
@group("edge")
def test_command_case_insensitive(ctx):
    """Tên lệnh viết thường hay lẫn chữ hoa vẫn bị che (client gõ sai vẫn không được làm lộ mật khẩu)"""
    c = hello(ctx, "A")
    c.call("login", "u1", "MatKhau123", code=301)
    c.call("LoGiN", "u1", "MatKhau123", code=301)
    c.call("register", "u1", "a@b.vn", "SecretPw1", "", code=301)
    c.call("book", "ECONOMY", "a@b.vn", "101", "", "1", "Nguyen A", "", "0123456789012", "", "", code=301)
    c.call("ReSuMe", "tokentokentoken", code=301)
    ev = mine(read_log(ctx), c)
    for want in ("login|2|u1|***", "LoGiN|3|u1|***", "register|4|u1|a@b.vn|***|", "book|5|ECONOMY|a@b.vn|101||1|Nguyen A||***||", "ReSuMe|6|***"):
        expect_text(ev, "RECV", want)
    no_secret(ctx)


@group("edge")
def test_percent_encoded_command_masked(ctx):
    """LOG%49N chạy như LOGIN ở phía server nên mật khẩu vẫn phải bị che; %00 trong tên lệnh dừng việc giải mã"""
    c = hello(ctx, "A")
    c.raw("LOG%49N|3|u1|MatKhau123\n")
    c.expect("3", 301)   # sau khi giải mã tên lệnh là LOGIN; ở bài này chưa có LOGIN nên 301
    c.raw("%4cOGIN|4|u1|MatKhau123\n")
    c.expect("4", 301)
    c.raw("LOGIN%00x|5|u1|MatKhau123\n")
    c.expect("0", 300)
    ev = mine(read_log(ctx), c)
    for want in ("LOG%49N|3|u1|***", "%4cOGIN|4|u1|***", "LOGIN%00x|5|u1|***"):
        expect_text(ev, "RECV", want)
    no_secret(ctx)


@group("edge")
def test_bad_lines_are_logged(ctx):
    """Dòng sai cú pháp vẫn có dòng RECV (nguyên văn) và dòng SEND RES|0|300"""
    c = hello(ctx, "A")
    c.raw("%zz|1|a\n")
    c.expect("0", 300)
    c.raw("PING\n")
    c.expect("0", 300)
    ev = mine(read_log(ctx), c)
    expect_text(ev, "RECV", "%zz|1|a")
    expect_text(ev, "RECV", "PING")
    sends = texts(ev, "SEND")
    if sum(1 for s in sends if s.startswith("RES|0|300|")) != 2:
        raise Fail(WA, f"phải có hai dòng SEND RES|0|300|..., log có {sends!r}")


@group("edge")
def test_empty_and_spaces(ctx):
    """Dòng rỗng và trường rỗng được ghi đúng; trường mật khẩu rỗng không bị che"""
    c = hello(ctx, "A")
    c.raw("\n")
    c.expect("0", 300)
    c.call("LOGIN", "u1", "", code=301)
    ev = mine(read_log(ctx), c)
    expect_text(ev, "RECV", "")
    expect_text(ev, "RECV", "LOGIN|2|u1|")


@group("edge")
def test_control_bytes_do_not_forge_lines(ctx):
    """Byte điều khiển trong dòng (ESC, CR giữa dòng) được thay bằng '?' để không giả được dòng log hay màu terminal; %0A giữ nguyên chữ"""
    c = hello(ctx, "A")
    c.raw("PING|1|a\x1b[31mb\rc\x01\x7fd\n")
    c.expect("1", 302)
    c.raw("PING|2|x%0Ay\n")
    c.expect("2", 302)
    raw = ctx.read_file(LOG)
    if "\x1b" in raw or "\r" in raw or "\x01" in raw or "\x7f" in raw:
        raise Fail(WA, "file log chứa byte điều khiển")
    ev = mine(read_log(ctx), c)
    expect_text(ev, "RECV", "PING|1|a?[31mb?c??d")
    expect_text(ev, "RECV", "PING|2|x%0Ay")


@group("edge")
def test_cr_before_lf_stripped(ctx):
    """CRLF ở cuối dòng không để lại ký tự lạ trong log"""
    c = connect(ctx, "A")
    c.raw("HELLO|1|1|judge\r\n")
    c.expect("1", 100, "1.0", near_now, "900")
    ev = mine(read_log(ctx), c)
    expect_text(ev, "RECV", "HELLO|1|1|judge")


@group("edge")
def test_long_line_logged_briefly(ctx):
    """Dòng quá dài chỉ để lại một dòng RECV ngắn (không chép hàng nghìn byte vào log) và một dòng SEND RES|0|303"""
    c = hello(ctx, "A")
    c.raw("Z" * 50000 + "\n")
    c.expect("0", 303)
    c.call("PING", want=[near_now])
    log = ctx.read_file(LOG)
    if "ZZZZZZZZZZ" in log:
        raise Fail(WA, "log chứa nội dung của dòng quá dài")
    ev = mine(read_log(ctx), c)
    recv = texts(ev, "RECV")
    if len(recv) != 3 or not recv[1].startswith("("):
        raise Fail(WA, f"dòng quá dài phải để lại đúng một dòng RECV dạng '(...)' ở giữa; RECV của kết nối: {recv!r}")
    if not any(s.startswith("RES|0|303|") for s in texts(ev, "SEND")):
        raise Fail(WA, "thiếu dòng SEND RES|0|303")


@group("edge")
def test_escaped_chars_logged_as_sent(ctx):
    """Log ghi dòng thô trước khi giải mã: %7C và %25 giữ nguyên dạng đã thoát, cả ở RECV lẫn SEND"""
    c = hello(ctx, "A")
    c.raw("HELLO|9|1|a%7Cb%25c\n")
    c.expect("9", 305)
    ev = mine(read_log(ctx), c)
    expect_text(ev, "RECV", "HELLO|9|1|a%7Cb%25c")


@group("edge")
@args("{port}", "1", "900", "server.log")
def test_busy_reject_logged_cleanly(ctx):
    """Client bị từ chối (đủ max_clients = 1) không làm hỏng khuôn dòng log của client đang giữ chỗ"""
    a = hello(ctx, "A")
    x = connect(ctx, "X")
    x.expect("0", 903)
    a.call("PING", want=[near_now])
    ev = read_log(ctx)
    if not mine(ev, a):
        raise Fail(WA, "mất log của client đang giữ chỗ")


@group("edge")
@args("{port}", "32", "900", "old.log")
def test_log_is_appended(ctx):
    """File log đã có nội dung được giữ lại (mở chế độ nối thêm), không bị cắt rỗng"""
    c = hello(ctx, "A")
    c.call("PING", want=[near_now])
    raw = ctx.read_file("old.log")
    if "dong-cu-1" not in raw or "dong-cu-2" not in raw:
        raise Fail(WA, "log cũ bị ghi đè hoặc cắt rỗng khi khởi động")
    if raw.index("dong-cu-2") > raw.index("CONNECT"):
        raise Fail(WA, "dòng log mới phải nằm sau dòng log cũ")


@group("edge")
@args("{port}", "32", "900", "custom_name.txt")
def test_log_path_from_argument(ctx):
    """Tên file log lấy từ tham số thứ 4"""
    c = hello(ctx, "A")
    ev = read_log(ctx, "custom_name.txt")
    if not mine(ev, c):
        raise Fail(WA, "không thấy log của client trong file được chỉ định")


@group("edge")
def test_flushed_immediately(ctx):
    """Dòng log được đẩy xuống file ngay (không chờ đóng chương trình): đọc file ngay sau khi nhận phản hồi đã thấy"""
    c = hello(ctx, "A")
    c.call("PING", want=[near_now])
    ev = mine(read_log(ctx, wait=0.0), c)
    if [e["kind"] for e in ev][-2:] != ["RECV", "SEND"]:
        raise Fail(WA, f"log chưa có dòng RECV/SEND của PING ngay sau khi nhận phản hồi: {[e['kind'] for e in ev]}")


@group("edge")
def test_timestamp_format(ctx):
    """Giờ dạng ISO 8601 có độ lệch múi giờ (2026-12-10T14:03:22+07:00) và gần với giờ thật"""
    c = hello(ctx, "A")
    ev = mine(read_log(ctx), c)
    import datetime
    stamp = datetime.datetime.fromisoformat(ev[0]["ts"])
    delta = abs((datetime.datetime.now(datetime.timezone.utc) - stamp).total_seconds())
    if delta > 30:
        raise Fail(WA, f"giờ trong log {ev[0]['ts']} lệch {delta:.0f} giây so với giờ thật")


# ---------------------------------------------------------------- đồng thời
@group("concurrency")
@timeout(20)
def test_thirty_clients_no_interleaving(ctx):
    """30 client cùng gửi 60 dòng (có LOGIN) trong cùng lúc: mọi dòng log nguyên vẹn, đủ số lượng, không lộ mật khẩu, không chen nhau"""
    n_clients, n_lines = 30, 60
    clients = [hello(ctx, f"C{i}") for i in range(n_clients)]
    errors = []

    def work(i, pc):
        try:
            pending = []
            for k in range(n_lines):
                if k % 3 == 0:
                    pending.append((pc.send("LOGIN", f"user{i:02d}", "MatKhau123"), 301))
                else:
                    pending.append((pc.send("PING"), 100))
            for id, code in pending:
                pc.expect_any(id, code, timeout=5)
        except Fail as f:
            errors.append(f.message)

    threads = [threading.Thread(target=work, args=(i, pc)) for i, pc in enumerate(clients)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if errors:
        raise Fail(WA, errors[0])
    ev = read_log(ctx, wait=0.5)
    for i, pc in enumerate(clients):
        mine_ = mine(ev, pc)
        recv = [e for e in mine_ if e["kind"] == "RECV"]
        send = [e for e in mine_ if e["kind"] == "SEND"]
        if len(recv) != n_lines + 1 or len(send) != n_lines + 1:
            raise Fail(WA, f"{pc.name}: log có {len(recv)} RECV và {len(send)} SEND, cần {n_lines + 1}")
        for k, e in enumerate(recv[1:], start=0):
            want = f"LOGIN|{k + 2}|user{i:02d}|***" if k % 3 == 0 else f"PING|{k + 2}"
            if e["text"] != want:
                raise Fail(WA, f"{pc.name}: dòng RECV thứ {k + 2} là {e['text']!r}, mong đợi {want!r}")
    no_secret(ctx)


@group("concurrency")
def test_log_has_one_line_per_event_under_load(ctx):
    """Tổng số dòng log đúng bằng số sự kiện: không dòng nào bị dính hay bị cắt đôi"""
    cs = [hello(ctx, f"C{i}") for i in range(10)]
    for c in cs:
        c.raw("PING|10\n" * 20)
    for c in cs:
        for _ in range(20):
            c.expect("10", 100, near_now)
    ev = read_log(ctx)
    expected = 10 * (1 + 2 + 40)
    if len(ev) != expected:
        raise Fail(WA, f"log có {len(ev)} sự kiện, mong đợi {expected} (10 kết nối × (CONNECT + HELLO + 20 PING))")


# ---------------------------------------------------------------- bền vững
@group("robust")
def test_abrupt_disconnect_logged(ctx):
    """Client đóng hoặc reset giữa chừng vẫn để lại dòng CLOSE; server tiếp tục phục vụ"""
    a = hello(ctx, "A")
    b = hello(ctx, "B")
    a.close()
    b.c.reset()
    time.sleep(0.3)
    ev = read_log(ctx)
    for pc in (a, b):
        if mine(ev, pc)[-1]["kind"] != "CLOSE":
            raise Fail(WA, f"{pc.name}: thiếu dòng CLOSE sau khi client ngắt")
    hello(ctx, "C").call("PING", want=[near_now])


@group("robust")
def test_log_never_leaks_secret_in_any_form(ctx):
    """Mật khẩu viết bằng mọi kiểu lệnh (chữ thường, %XX, CRLF, chia mảnh) không bao giờ xuất hiện trong log"""
    c = hello(ctx, "A")
    c.raw("lOgIn|2|u1|MatKhau123\r\n")
    c.expect("2", 301)
    c.c.send_slowly("LOGIN|3|u1|MatKhau123\n", chunk=3, delay=0.002)
    c.expect("3", 301)
    c.raw("%4cOGIN|4|u1|MatKhau123\nREGISTER|5|u|e@x.vn|SecretPw1|\n")
    c.expect("4", 301)
    c.expect("5", 301)
    no_secret(ctx)
