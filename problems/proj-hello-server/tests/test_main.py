# Thư viện: judge/runner/suite_proj.py (giao thức dòng của project, docs/protocol.md)
import random
import socket
import time

from njlib import BLOCKED, LIMIT, WA, Fail, args, group, sample, timeout
from suite_proj import PC, UNIX, connect, enc, fmt, hello, near_now

DEFAULT_ARGS = ("{port}", "32", "900")


def hello_ok(c, version="1", hold="900"):
    c.call("HELLO", version, "judge", want=["1.0", near_now, hold])


def check(c, id, code, *want):
    return c.expect(id, code, *want)


# ---------------------------------------------------------------- mẫu
@sample
def test_example_session(ctx):
    """Ví dụ trong đề: HELLO, PING, QUIT"""
    c = connect(ctx, "A")
    hello_ok(c)
    c.call("PING", want=[near_now])
    id = c.send("QUIT")
    c.expect(id, 100, )
    c.expect_closed()


@sample
def test_each_error_code(ctx):
    """Mỗi mã lỗi của lõi một lần: 300, 301, 302, 303, 304 (và 305 khi HELLO lần hai)"""
    c = connect(ctx, "A")
    c.call("PING", code=304)
    c.call("HELLO", "2", "judge", code=304)
    c.call("FOO", code=301)
    c.raw("%zz\n")
    c.expect("0", 300)
    c.call("HELLO", "1", code=302)
    hello_ok(c)
    c.call("HELLO", "1", "judge", code=305)
    c.raw("x" * 5000 + "\n")
    c.expect("0", 303)
    c.call("PING", code=100, want=[near_now])


# ---------------------------------------------------------------- cơ bản
@group("basic")
def test_hello_response_fields(ctx):
    """HELLO trả RES|id|100|OK|1.0|<giờ server>|<số giây giữ ghế>"""
    c = connect(ctx)
    f = c.call("HELLO", "1", "cli-0.1", want=["1.0", UNIX, "900"])
    if not near_now(f[1]):
        raise Fail(WA, f"giờ server {f[1]} lệch quá 5 giây so với giờ thật")


@group("basic")
def test_ping_pong(ctx):
    """PING trả PONG kèm giờ server; gọi nhiều lần"""
    c = hello(ctx)
    for _ in range(5):
        c.call("PING", want=[near_now])


@group("basic")
def test_quit_closes(ctx):
    """QUIT trả 100 BYE rồi server đóng kết nối; không có thêm dữ liệu nào"""
    c = hello(ctx)
    id = c.send("QUIT")
    f = c.read()
    if f[:3] != ["RES", id, "100"] or f[3] != "BYE":
        raise Fail(WA, f"QUIT phải trả RES|{id}|100|BYE, nhận được {fmt(f)!r}")
    c.expect_closed()


@group("basic")
def test_request_id_echoed(ctx):
    """Phản hồi mang lại đúng request id (kể cả 2147483647); id không cần tăng dần"""
    c = hello(ctx)
    for id in ("7", "2147483647", "1", "99", "10", "123456789"):
        c.expect(c.send("PING", id=id), 100, near_now)


@group("basic")
def test_states_before_hello(ctx):
    """Chưa HELLO: PING nhận 304; lệnh lạ nhận 301; QUIT dùng được; HELLO sai phiên bản nhận 304 và vẫn chưa HELLO"""
    c = connect(ctx)
    c.call("PING", code=304)
    c.call("FOO", code=301)
    c.call("LOGIN", "u", "p", code=301)
    c.call("HELLO", "2", "judge", code=304)
    c.call("HELLO", "", "judge", code=304)
    c.call("PING", code=304)
    hello_ok(c)
    c.call("PING", want=[near_now])
    d = connect(ctx)
    id = d.send("QUIT")
    d.expect(id, 100)
    d.expect_closed()


@group("basic")
def test_hello_twice_is_305(ctx):
    """HELLO khi đã READY nhận 305 (lệnh không được phép ở trạng thái này), vẫn dùng tiếp được"""
    c = hello(ctx)
    c.call("HELLO", "1", "judge", code=305)
    c.call("HELLO", "9", "judge", code=305)
    c.call("PING", want=[near_now])


@group("basic")
def test_unknown_command(ctx):
    """Lệnh không tồn tại nhận 301 với đúng request id; tên lệnh phân biệt chữ hoa"""
    c = hello(ctx)
    for name in ("FOO", "ping", "Ping", "SEARCHX", "A", "ABCDEFGHIJKLMNO"):
        c.call(name, code=301)
    c.call("PING", want=[near_now])


# ---------------------------------------------------------------- biên
@group("edge")
def test_field_count_exact(ctx):
    """Sai số trường nhận 302 với đúng request id: HELLO phải 4 trường, PING và QUIT phải 2"""
    c = connect(ctx)
    c.call("HELLO", "1", code=302)
    c.call("HELLO", "1", "a", "b", code=302)
    c.call("HELLO", code=302)
    hello_ok(c)
    c.call("PING", "x", code=302)
    c.call("PING", "", code=302)
    c.call("QUIT", "x", code=302)
    c.call("PING", want=[near_now])


@group("edge")
def test_state_checked_before_field_count(ctx):
    """Thứ tự kiểm tra: trạng thái (304/305) trước số trường (302)"""
    c = connect(ctx)
    c.call("PING", "extra", code=304)
    hello_ok(c)
    c.call("HELLO", "1", code=305)


@group("edge")
def test_bad_request_id(ctx):
    """request id sai (0, 01, âm, chữ, rỗng, > 2147483647) nhận RES|0|300; server vẫn phục vụ tiếp"""
    c = hello(ctx)
    for bad in ("0", "01", "-1", "abc", "", "2147483648", "99999999999", "1x", " 1", "1 ", "+1", "00", "4294967297"):
        id = c.send("PING", id=bad)
        c.expect("0", 300)
    c.call("PING", want=[near_now])


@group("edge")
def test_missing_id_or_command(ctx):
    """Dòng không có request id, không có tên lệnh, hoặc tên lệnh quá 15 byte nhận RES|0|300"""
    c = hello(ctx)
    for line in ("PING", "", "|1", "|", "||", "PING|", "ABCDEFGHIJKLMNOP|1", "ABCDEFGHIJKLMNOPQRSTUVWXYZ|1|2"):
        c.raw(line + "\n")
        c.expect("0", 300)
    c.call("PING", want=[near_now])


@group("edge")
def test_command_name_limit(ctx):
    """Tên lệnh 15 byte còn hợp lệ (301); 16 byte là 300"""
    c = hello(ctx)
    c.call("ABCDEFGHIJKLMNO", code=301)
    c.raw("ABCDEFGHIJKLMNOP|3\n")
    c.expect("0", 300)
    c.call("PING", want=[near_now])


@group("edge")
def test_percent_decoding(ctx):
    """%XX trong trường được giải mã sau khi tách: P%49NG chạy như PING; %7C không tách trường; % hỏng hay %00 nhận RES|0|300"""
    c = hello(ctx)
    c.raw("P%49NG|5\n")
    c.expect("5", 100, near_now)
    c.raw("%50ING|6\n")
    c.expect("6", 100, near_now)
    c.raw("HELLO|7|1|cli%7Cent\n")   # đã READY nên 305, nhưng đủ 4 trường: %7C không tạo thêm trường
    c.expect("7", 305)
    for bad in ("PING|8|%zz", "PING|9|%", "PING|10|%4", "PING|11|%00", "PI%NG|12", "PING|13|a%0", "%00|14"):
        c.raw(bad + "\n")
        c.expect("0", 300)
    c.call("PING", want=[near_now])


@group("edge")
def test_percent_not_decoded_twice(ctx):
    """%2549 giải mã đúng một lần thành %49, không thành I: lệnh %2549NG là lệnh lạ 301"""
    c = hello(ctx)
    c.raw("PING|1|%2541\n")
    c.expect("1", 302)
    c.raw("%2549NG|2\n")
    c.expect("2", 301)


@group("edge")
def test_field_limit_64(ctx):
    """Đúng 64 trường: tới được dispatch (PING có 64 trường nhận 302 với đúng id); 65 trường nhận RES|0|302"""
    c = hello(ctx)
    c.raw("|".join(["PING", "5"] + ["x"] * 62) + "\n")
    c.expect("5", 302)
    c.raw("|".join(["PING", "6"] + ["x"] * 63) + "\n")
    c.expect("0", 302)
    c.raw("|".join(["PING", "7"] + [""] * 62) + "\n")
    c.expect("7", 302)
    c.raw("|".join(["PING", "8"] + ["%zz"] + ["x"] * 62) + "\n")
    c.expect("0", 300)   # lỗi % ở trường thứ 3 gặp trước khi đếm tới trường 65
    c.call("PING", want=[near_now])


@group("edge")
def test_line_length_limit(ctx):
    """Dòng 4096 byte tính cả LF còn hợp lệ; 4097 byte là quá dài: RES|0|303 đúng một lần rồi đọc tiếp bình thường"""
    c = hello(ctx)
    body = "FOO|1|"
    c.raw(body + "x" * (4095 - len(body)) + "\n")
    c.expect("1", 301)
    c.raw(body + "x" * (4096 - len(body)) + "\n")
    c.expect("0", 303)
    c.raw(body + "x" * (4097 - len(body)) + "\n")
    c.expect("0", 303)
    c.call("PING", want=[near_now])
    c.expect_silence(0.2)


@group("edge")
def test_long_line_split_and_followed(ctx):
    """Dòng rất dài (100 KB) đến từng mảnh rồi tới một dòng PING ngay sau đó: chỉ một 303, PING vẫn được trả lời"""
    c = hello(ctx)
    c.raw("A" * 3000)
    time.sleep(0.05)
    c.raw("B" * 5000)
    time.sleep(0.05)
    c.raw("C" * 100000 + "\nPING|9\n")
    c.expect("0", 303)
    c.expect("9", 100, near_now)
    c.expect_silence(0.2)


@group("edge")
def test_long_line_without_lf_reported_early(ctx):
    """4096 byte không có LF đã bị báo 303 (không chờ LF); phần còn lại tới LF bị bỏ, dòng sau dùng được"""
    c = hello(ctx)
    c.raw("Z" * 4096)
    c.expect("0", 303, timeout=1.0)
    c.raw("Z" * 10 + "\n")
    c.expect_silence(0.2)
    c.call("PING", want=[near_now])


@group("edge")
def test_crlf_accepted(ctx):
    """Server bỏ một CR ngay trước LF; không bao giờ gửi CR"""
    c = connect(ctx)
    c.raw("HELLO|1|1|judge\r\n")
    c.expect("1", 100, "1.0", near_now, "900")
    c.raw("PING|2\r\n")
    c.expect("2", 100, near_now)
    c.raw("PING|3\r\r\n")   # CR thừa: còn một CR trong dòng nên là id "3\r" -> sai id
    c.expect("0", 300)
    c.raw("\r\n")
    c.expect("0", 300)


@group("edge")
def test_empty_line_and_garbage(ctx):
    """Dòng rỗng, byte điều khiển, UTF-8, '|' lẻ: trả RES|0|300 hoặc 301/302 đúng luật, không bao giờ im lặng hay đóng kết nối"""
    c = hello(ctx)
    c.raw("\n")
    c.expect("0", 300)
    c.raw("\x01\x02|1\n")
    c.expect("1", 301)
    c.raw("Hà Nội|2\n")
    c.expect("2", 301)   # tên lệnh 9 byte UTF-8 (nhỏ hơn 16): hợp lệ về độ dài, nhưng không phải lệnh nào
    c.call("PING", want=[near_now])


@group("edge")
def test_quit_in_any_state(ctx):
    """QUIT trước HELLO và sau HELLO đều trả BYE; QUIT sai số trường không đóng kết nối"""
    c = connect(ctx)
    c.call("QUIT", "x", code=302)
    id = c.send("QUIT")
    c.expect(id, 100)
    c.expect_closed()


# ---------------------------------------------------------------- tham số
def _hold_case(value, expected):
    @group("edge")
    @args("{port}", "32", value)
    def fn(ctx):
        c = connect(ctx)
        c.call("HELLO", "1", "judge", want=["1.0", near_now, expected])
    fn.__doc__ = f"hold_seconds = {value!r} thì HELLO báo {expected}"
    fn.__name__ = "test_hold_" + "".join(ch if ch.isalnum() else "_" for ch in value or "empty")
    return fn


for _v, _e in (("120", "120"), ("1", "1"), ("86400", "86400"), ("900", "900"), ("0", "900"), ("-5", "900"), ("abc", "900"),
               ("86401", "900"), ("12x", "900"), ("", "900"), ("1.5", "900"), ("99999999999999999999", "900")):
    _fn = _hold_case(_v, _e)
    globals()[_fn.__name__] = _fn


@group("edge")
@args("{port}")
def test_hold_default_when_missing(ctx):
    """Không có tham số hold_seconds thì mặc định 900"""
    c = connect(ctx)
    c.call("HELLO", "1", "judge", want=["1.0", near_now, "900"])


# ---------------------------------------------------------------- giới hạn client
@group("concurrency")
@args("{port}", "3", "900")
def test_client_limit(ctx):
    """./server <cổng> 3: client thứ 4 nhận RES|0|903|... rồi bị đóng; client cũ không bị ảnh hưởng"""
    cs = [hello(ctx, f"C{i}") for i in range(3)]
    for k in range(3):
        x = connect(ctx, f"X{k}")
        x.expect("0", 903)
        x.expect_closed()
    for c in cs:
        c.call("PING", want=[near_now])


@group("concurrency")
@args("{port}", "2", "900")
def test_slot_released(ctx):
    """Chỗ được trả lại khi client QUIT, đóng bình thường hoặc bị reset; kết nối bị từ chối không chiếm chỗ"""
    a, b = hello(ctx, "A"), hello(ctx, "B")
    x = connect(ctx, "X")
    x.expect("0", 903)
    x.expect_closed()
    id = a.send("QUIT")
    a.expect(id, 100)
    a.expect_closed()
    time.sleep(0.15)
    c = hello(ctx, "C")
    x = connect(ctx, "X2")
    x.expect("0", 903)
    b.close()
    time.sleep(0.15)
    d = hello(ctx, "D")
    c.c.reset()
    time.sleep(0.15)
    e = hello(ctx, "E")
    for k in (d, e):
        k.call("PING", want=[near_now])


@group("concurrency")
@args("{port}", "1", "900")
def test_limit_one(ctx):
    """Giới hạn 1: kết nối thứ hai bị từ chối ngay cả khi người đầu đang im lặng"""
    a = connect(ctx, "A")
    time.sleep(0.1)
    b = connect(ctx, "B")
    b.expect("0", 903)
    a.call("HELLO", "1", "judge", want=["1.0", near_now, "900"])


@group("concurrency")
@args("{port}", "64", "900")
def test_sixty_four_clients(ctx):
    """64 client cùng kết nối, HELLO và PING xen kẽ; client thứ 65 nhận 903"""
    cs = [hello(ctx, f"C{i}") for i in range(64)]
    for round_ in range(3):
        ids = [(c, c.send("PING")) for c in cs]
        for c, id in ids:
            c.expect(id, 100, near_now)
    x = connect(ctx, "X")
    x.expect("0", 903)
    x.expect_closed()


@group("concurrency")
def test_idle_client_does_not_block(ctx):
    """Một client im lặng hoặc gửi dở dòng không làm treo client khác"""
    idle = connect(ctx, "idle")
    half = connect(ctx, "half")
    half.raw("HELLO|1|1|jud")
    with ctx.verdict(BLOCKED):
        for k in range(3):
            c = hello(ctx, f"B{k}")
            c.call("PING", want=[near_now], timeout=0.5)
    half.raw("ge\n")
    half.expect("1", 100, "1.0", near_now, "900")
    idle.call("PING", code=304)


# ---------------------------------------------------------------- luồng TCP
@group("stream")
def test_byte_by_byte(ctx):
    """Mỗi lệnh bị cắt vụn từng byte"""
    c = connect(ctx)
    for line, want in (("HELLO|1|1|judge\n", (100, ["1.0", near_now, "900"])), ("PING|2\n", (100, [near_now])), ("FOO|3\n", (301, [...])),
                       ("PING|4|x\n", (302, [...]))):
        c.c.send_slowly(line, chunk=1, delay=0.003)
        c.expect(line.split("|")[1].strip(), want[0], *want[1])


@group("stream")
def test_pipelined_in_one_send(ctx):
    """100 lệnh dính nhau trong một lần gửi: phản hồi về đúng thứ tự"""
    c = connect(ctx)
    lines = ["HELLO|1|1|judge"] + [f"PING|{i}" for i in range(2, 100)] + ["FOO|100"]
    c.raw("".join(x + "\n" for x in lines))
    c.expect("1", 100, "1.0", near_now, "900")
    for i in range(2, 100):
        c.expect(str(i), 100, near_now)
    c.expect("100", 301)


@group("stream")
def test_half_line_then_rest(ctx):
    """Nửa dòng, nghỉ, rồi nửa còn lại; dòng chưa có LF thì chưa được trả lời"""
    c = connect(ctx)
    c.raw("HELLO|1|")
    time.sleep(0.15)
    c.raw("1|judge")
    c.expect_silence(0.2)
    c.raw("\nPING|2")
    c.expect("1", 100, "1.0", near_now, "900")
    c.expect_silence(0.15)
    c.raw("\n")
    c.expect("2", 100, near_now)


@group("stream")
def test_random_fragments(ctx):
    """300 lệnh ngẫu nhiên cắt thành mảnh 1–20 byte"""
    rng = ctx.rng
    c = connect(ctx)
    lines = ["HELLO|1|1|judge"]
    want = [(1, 100, ["1.0", near_now, "900"])]
    for i in range(2, 302):
        k = rng.randrange(4)
        if k == 0:
            lines.append(f"PING|{i}")
            want.append((i, 100, [near_now]))
        elif k == 1:
            lines.append(f"X{rng.randrange(1000)}|{i}")
            want.append((i, 301, [...]))
        elif k == 2:
            lines.append(f"PING|{i}|x")
            want.append((i, 302, [...]))
        else:
            lines.append(f"HELLO|{i}|1|a")
            want.append((i, 305, [...]))
    c.c.send_chunks("".join(x + "\n" for x in lines), rng, 1, 20, delay=0)
    for i, code, pat in want:
        c.expect(str(i), code, *pat)


# ---------------------------------------------------------------- bền vững
@group("robust")
def test_abrupt_disconnects(ctx):
    """Client đóng ngay sau khi gửi (không đọc phản hồi), gửi dở dòng rồi đóng, hoặc reset: server không chết"""
    for i in range(40):
        c = connect(ctx, f"c{i}")
        if i % 4 == 0:
            c.raw("HELLO|1|1|judge\nPING|2\n")
            c.close()
        elif i % 4 == 1:
            c.raw("HELLO|1|1|jud")
            c.close()
        elif i % 4 == 2:
            c.raw("PING|1\n" * 20)
            c.c.reset()
        else:
            c.raw("A" * 9000)
            c.c.reset()
    time.sleep(0.2)
    ctx.expect_alive()
    c = hello(ctx)
    c.call("PING", want=[near_now])


@group("robust")
@timeout(20)
def test_no_fd_leak(ctx):
    """300 lượt kết nối rồi ngắt liên tiếp (QUIT, đóng, RST); bài nộp chỉ có 256 file descriptor"""
    for i in range(300):
        c = hello(ctx, f"c{i}")
        if i % 3 == 0:
            id = c.send("QUIT")
            c.expect(id, 100)
            c.expect_closed()
        elif i % 3 == 1:
            c.close()
        else:
            c.c.reset()
        if i % 50 == 49:
            time.sleep(0.1)
    hello(ctx).call("PING", want=[near_now])


@group("robust")
def test_half_close_still_answered(ctx):
    """Client gửi lệnh rồi đóng chiều gửi (FIN): mọi lệnh đã gửi vẫn được trả lời, rồi server đóng"""
    c = connect(ctx)
    c.raw("HELLO|1|1|judge\nPING|2\nFOO|3\n")
    c.c.shutdown_write()
    c.expect("1", 100, "1.0", near_now, "900")
    c.expect("2", 100, near_now)
    c.expect("3", 301)
    c.expect_closed()


@group("robust")
def test_binary_garbage(ctx):
    """256 byte giá trị bất kỳ rồi một PING hợp lệ: server không chết, PING vẫn được trả lời"""
    c = hello(ctx)
    c.c.send(bytes(b for b in range(256) if b != 10) + b"\n")
    c.read()
    c.call("PING", want=[near_now])


# ---------------------------------------------------------------- mô hình
def model(state, line, rng=None):
    """Trả (id, mã, các mẫu trường, đóng?) mong đợi cho một dòng (không gồm LF); state = {'s': 'C'|'R'}"""
    raw = line
    parts = raw.split("|")
    try:
        fields = []
        for idx, p in enumerate(parts):
            if idx == 64:
                return ("0", 302, [...], False)
            b = p.encode()
            out, i = bytearray(), 0
            while i < len(b):
                if b[i] == 0x25:
                    h = b[i + 1:i + 3].decode()
                    if len(h) < 2 or any(ch not in "0123456789abcdefABCDEF" for ch in h) or int(h, 16) == 0:
                        raise ValueError
                    out.append(int(h, 16))
                    i += 3
                else:
                    out.append(b[i])
                    i += 1
            fields.append(out.decode("utf-8", "replace"))
    except ValueError:
        return ("0", 300, [...], False)
    cmd = fields[0]
    rid = fields[1] if len(fields) > 1 else ""
    ok_id = len(rid) > 0 and len(rid) <= 10 and rid.isascii() and rid.isdigit() and rid[0] != "0" and int(rid) <= 2147483647
    if len(fields) < 2 or cmd == "" or len(cmd.encode()) >= 16 or not ok_id:
        return ("0", 300, [...], False)
    s = state["s"]
    if cmd == "HELLO":
        if s != "C":
            return (rid, 305, [...], False)
        if len(fields) != 4:
            return (rid, 302, [...], False)
        if fields[2] != "1":
            return (rid, 304, [...], False)
        state["s"] = "R"
        return (rid, 100, ["1.0", near_now, "900"], False)
    if cmd == "PING":
        if s == "C":
            return (rid, 304, [...], False)
        if len(fields) != 2:
            return (rid, 302, [...], False)
        return (rid, 100, [near_now], False)
    if cmd == "QUIT":
        if len(fields) != 2:
            return (rid, 302, [...], False)
        return (rid, 100, [], True)
    return (rid, 301, [...], False)


def random_line(rng):
    cmd = rng.choice(["HELLO", "HELLO", "PING", "PING", "PING", "QUIT", "FOO", "ping", "P%49NG", "A" * 15, "A" * 16, "", "%zz", "HELLO%"])
    rid = rng.choice(["1", "2", "3", "77", "2147483647", "2147483648", "0", "01", "x", "", "9" * 10])
    nf = rng.choice([0, 0, 0, 1, 2, 3, 62, 63])
    version = rng.choice(["1", "1", "1", "2", "", "01"])
    if cmd.startswith("HELLO") and rng.random() < 0.7:
        fields = [version, "cli"] + ["x"] * max(0, nf - 2)
    else:
        fields = [rng.choice(["x", "", "%7C", "%25", "%zz", "a b"]) for _ in range(nf)]
    return "|".join([cmd, rid] + fields)


@group("robust")
@timeout(20)
def test_random_lines_vs_model(ctx):
    """1500 dòng ngẫu nhiên (lệnh, id, số trường, % hỏng, id sai) so với mô hình; QUIT thì kết nối lại"""
    rng = ctx.rng
    c, st = connect(ctx), {"s": "C"}
    for k in range(1500):
        line = random_line(rng)
        id, code, pat, closed = model(st, line)
        c.raw(line + "\n")
        c.expect(id, code, *pat)
        if closed:
            c.expect_closed()
            c, st = connect(ctx), {"s": "C"}


@group("stress")
@timeout(20)
def test_many_clients_lockstep(ctx):
    """32 client xen kẽ 1500 lệnh ngẫu nhiên, từng lệnh một, so với mô hình"""
    rng = ctx.rng
    cs = [[connect(ctx, f"C{i}"), {"s": "C"}] for i in range(32)]
    for k in range(1500):
        pair = rng.choice(cs)
        line = random_line(rng)
        if line.split("|")[0] == "QUIT":
            continue
        id, code, pat, closed = model(pair[1], line)
        pair[0].raw(line + "\n")
        pair[0].expect(id, code, *pat)


@group("stress")
@timeout(20)
def test_long_pipelined_session(ctx):
    """3000 lệnh ngẫu nhiên gửi dồn trong một lần trên một kết nối"""
    rng = ctx.rng
    c, st = connect(ctx), {"s": "C"}
    plan = []
    for _ in range(3000):
        line = random_line(rng)
        if line.split("|")[0] == "QUIT":
            continue
        plan.append((line, model(st, line)))
    c.raw("".join(x + "\n" for x, _ in plan))
    for line, (id, code, pat, _) in plan:
        c.expect(id, code, *pat)
