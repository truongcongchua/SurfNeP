# Thiết kế: docs/TEST-DESIGN.md. Mô hình: judge/runner/suite_clinic.py. Server UDP: phiên gắn với địa chỉ người gửi.
from njlib import LIMIT, WA, Fail, cases, group, sample, timeout
import suite_clinic as K


def ask(u, req, want_lines, timeout=1.0):
    """Gửi một datagram, mong đợi đúng một datagram phản hồi gồm want_lines (mỗi dòng kết thúc bằng \\n)."""
    u.send(req)
    want = "".join(x + "\n" for x in ([want_lines] if isinstance(want_lines, str) else want_lines))
    got = u.recv(timeout, expecting=want)
    if got != want.encode():
        raise Fail(WA, f"{u.name}: gửi {req!r} mong đợi {want!r}, nhận được {got[:300]!r}")


class Sim:
    """Chạy song song bài nộp và mô hình: mỗi lệnh so phản hồi."""

    def __init__(self, ctx):
        self.ctx, self.m, self.socks = ctx, K.Model(), {}

    def sock(self, name):
        if name not in self.socks:
            self.socks[name] = self.ctx.udp(name)
        return self.socks[name]

    def __call__(self, name, req, timeout=1.0):
        u = self.sock(name)
        want = self.m.run(name, req)
        u.send(req)
        got = u.recv(timeout, expecting=want)
        if got != want.encode():
            raise Fail(WA, f"{name}: gửi {req!r} mong đợi {want!r}, nhận được {got[:300]!r}")

    def run(self, name, reqs):
        for r in reqs:
            self(name, r)


def patient(ctx, who="bn01", name=None):
    u = ctx.udp(name or who)
    ask(u, f"LOGIN {who}", "200 OK")
    return u


ALL_FREE = ["200 OK"] + K.TIMES + ["END"]


@sample
def test_example(ctx):
    """Ví dụ trong đề"""
    u = ctx.udp("A")
    ask(u, "SLOTS D1", ALL_FREE)
    ask(u, "BOOK D1 08:30", "401 NOT_LOGGED_IN")
    ask(u, "LOGIN bn01", "200 OK")
    ask(u, "BOOK D1 08:30", "200 OK")
    ask(u, "BOOK D1 09:00", "409 ALREADY_BOOKED")
    ask(u, "BOOK D2 08:30", "200 OK")
    ask(u, "MINE", ["200 OK", "D1|08:30", "D2|08:30", "END"])
    ask(u, "SLOTS D1", ["200 OK"] + [t for t in K.TIMES if t != "08:30"] + ["END"])
    ask(u, "QUIT", "200 OK")
    ask(u, "MINE", "401 NOT_LOGGED_IN")


@sample
def test_each_error_code(ctx):
    """Mỗi mã lỗi một lần"""
    a, b = ctx.udp("A"), ctx.udp("B")
    ask(a, "HELLO", "400 BAD_REQUEST")
    ask(a, "MINE", "401 NOT_LOGGED_IN")
    ask(a, "LOGIN bn33", "403 INVALID_ACCOUNT")
    ask(a, "SLOTS D9", "404 DOCTOR_NOT_FOUND")
    ask(a, "LOGIN bn02", "200 OK")
    ask(a, "BOOK D1 12:00", "404 SLOT_NOT_FOUND")
    ask(a, "BOOK D1 8:00", "400 BAD_REQUEST")
    ask(a, "BOOK D1 08:00", "200 OK")
    ask(b, "LOGIN bn03", "200 OK")
    ask(b, "BOOK D1 08:00", "409 SLOT_TAKEN")
    ask(b, "CANCEL D1 08:00", "403 NOT_YOURS")


@group("basic")
def test_session_by_address(ctx):
    """Phiên gắn với địa chỉ gửi: socket khác (dù cùng máy) là phiên khác; LOGIN lại ở cùng địa chỉ thì đổi bệnh nhân"""
    s = Sim(ctx)
    s.run("A", ["LOGIN bn05", "BOOK D3 10:00", "MINE"])
    s.run("B", ["MINE", "BOOK D3 10:30", "LOGIN bn06", "MINE", "BOOK D3 10:00", "BOOK D3 10:30"])
    s.run("A", ["MINE", "LOGIN bn06", "MINE", "LOGIN bn99", "MINE"])


@group("basic")
def test_bookings_belong_to_patient(ctx):
    """Lịch gắn với bệnh nhân: còn sau QUIT, thấy được từ địa chỉ khác đăng nhập cùng bệnh nhân"""
    s = Sim(ctx)
    s.run("A", ["LOGIN bn07", "BOOK D2 11:30", "QUIT", "MINE"])
    s.run("B", ["LOGIN bn07", "MINE", "CANCEL D2 11:30", "MINE"])
    s.run("C", ["SLOTS D2"])


@group("basic")
def test_reply_to_right_sender(ctx):
    """Nhiều client xen kẽ: mỗi phản hồi về đúng địa chỉ đã gửi yêu cầu"""
    s = Sim(ctx)
    for i in range(6):
        s(f"P{i}", f"LOGIN bn{i + 10:02d}")
    for i in range(6):
        s(f"P{i}", f"BOOK D{i % 3 + 1} {K.TIMES[i]}")
    for i in range(6):
        s(f"P{i}", "MINE")


@group("basic")
def test_check_priority(ctx):
    """BOOK: 400 → 401 → 404 DOCTOR → 404 SLOT → 409 ALREADY_BOOKED → 409 SLOT_TAKEN; CANCEL: … → 403 NOT_YOURS"""
    s = Sim(ctx)
    s.run("O", ["LOGIN bn20", "BOOK D1 09:00"])
    s.run("A", ["BOOK D9 xx:yy", "BOOK D9 99:99", "LOGIN bn21", "BOOK D9 99:99", "BOOK D1 99:99", "BOOK D1 09:00",
                "BOOK D1 09:30", "BOOK D1 09:00", "BOOK D1 10:00", "CANCEL D9 9:00", "CANCEL D9 09:00",
                "CANCEL D1 09:15", "CANCEL D1 09:00", "CANCEL D1 10:00", "CANCEL D1 09:30", "CANCEL D1 09:30"])


@group("basic")
def test_quit_frees_session(ctx):
    """QUIT xoá phiên của địa chỉ đó (cả khi chưa đăng nhập vẫn 200 OK); QUIT x là 400"""
    s = Sim(ctx)
    s.run("A", ["QUIT", "QUIT x", "LOGIN bn01", "MINE", "QUIT", "MINE", "QUIT", "LOGIN bn02", "MINE"])


@group("edge")
@cases("bn01", "bn09", "bn10", "bn19", "bn20", "bn29", "bn30", "bn31", "bn32", title="LOGIN {0}: hợp lệ")
def test_valid_patients(ctx, who):
    u = ctx.udp()
    ask(u, f"LOGIN {who}", "200 OK")
    ask(u, "MINE", ["200 OK", "END"])


@group("edge")
@cases("bn00", "bn33", "bn1", "bn001", "BN01", "bn0a", "bn2*", "xbn01", "bn01x", "sv01", "b", title="LOGIN {0!r}: 403")
def test_invalid_patients(ctx, who):
    u = ctx.udp()
    ask(u, f"LOGIN {who}", "403 INVALID_ACCOUNT")
    ask(u, "MINE", "401 NOT_LOGGED_IN")


@group("edge")
def test_time_formats(ctx):
    """Giờ: sai định dạng HH:MM là 400; đúng định dạng nhưng ngoài lịch (08:15, 12:00, 07:30, 25:61) là 404"""
    s = Sim(ctx)
    s("A", "LOGIN bn01")
    for t in ["8:00", "08:0", "0800", "08-00", "08:000", "aa:bb", "08:3a", " 08:00", "08:00:00", "08.00", ":0800",
              "08:15", "12:00", "07:30", "25:61", "00:00", "11:59", "11:30"]:
        s("A", f"BOOK D2 {t}")
    s("A", "MINE")


@group("edge")
def test_doctors_and_tokens(ctx):
    """Mã bác sĩ khớp cả chuỗi, phân biệt hoa thường; sai số thành phần / sai hoa thường là 400"""
    s = Sim(ctx)
    s.run("A", ["SLOTS d1", "SLOTS D4", "SLOTS D0", "SLOTS D11", "SLOTS D", "SLOTS", "SLOTS D1 D2", "slots D1",
                "LOGIN", "LOGIN bn01 bn02", "login bn01", "LOGIN bn01", "BOOK", "BOOK D1", "BOOK D1 08:00 x",
                "book D1 08:00", "BOOK d1 08:00", "CANCEL D1", "MINE x", "mine", "QUIT x", "MINE"])


@group("edge")
def test_request_endings(ctx):
    """Yêu cầu có thể kết thúc bằng \\n, \\r\\n hoặc không có gì; datagram rỗng là 400"""
    s = Sim(ctx)
    s.run("A", ["LOGIN bn01\n", "BOOK D1 08:00\r\n", "MINE\r", "SLOTS D1", "", "\n", "\r\n", "MINE\n"])


@group("edge")
def test_full_day(ctx):
    """Đặt kín cả 8 khung của một bác sĩ: SLOTS chỉ còn 200 OK và END"""
    s = Sim(ctx)
    for i, t in enumerate(K.TIMES):
        s(f"P{i}", f"LOGIN bn{i + 1:02d}")
        s(f"P{i}", f"BOOK D3 {t}")
    s("X", "SLOTS D3")
    s("P0", "CANCEL D3 08:00")
    s("X", "SLOTS D3")


@group("edge")
def test_one_patient_three_doctors(ctx):
    """Mỗi bác sĩ một lịch: được đặt với cả 3 bác sĩ; MINE sắp theo bác sĩ rồi theo giờ"""
    s = Sim(ctx)
    s.run("A", ["LOGIN bn04", "BOOK D3 08:00", "BOOK D1 11:30", "BOOK D2 09:30", "BOOK D2 08:00", "MINE",
                "CANCEL D1 11:30", "BOOK D1 08:00", "MINE"])


# ------------------------------ giới hạn 32 phiên ------------------------------

@group("concurrency")
@timeout(12)
def test_limit_32_sessions(ctx):
    """32 địa chỉ đã đăng nhập: địa chỉ thứ 33 LOGIN nhận 503; lệnh không cần đăng nhập vẫn được phục vụ;
    địa chỉ đã có phiên vẫn LOGIN lại được"""
    us = [patient(ctx, f"bn{i + 1:02d}", name=f"U{i}") for i in range(32)]
    x = ctx.udp("X")
    with ctx.verdict(LIMIT):
        ask(x, "LOGIN bn01", "503 SERVER_BUSY")
        ask(x, "MINE", "401 NOT_LOGGED_IN")
    ask(x, "SLOTS D1", ALL_FREE)
    ask(x, "LOGIN bn99", "403 INVALID_ACCOUNT")
    ask(us[5], "LOGIN bn30", "200 OK")
    ask(us[5], "MINE", ["200 OK", "END"])


@group("concurrency")
@timeout(12)
def test_quit_frees_slot(ctx):
    """QUIT trả lại chỗ: địa chỉ mới đăng nhập được, rồi lại đầy"""
    us = [patient(ctx, f"bn{i + 1:02d}", name=f"U{i}") for i in range(32)]
    x, y = ctx.udp("X"), ctx.udp("Y")
    with ctx.verdict(LIMIT):
        ask(x, "LOGIN bn01", "503 SERVER_BUSY")
        ask(us[0], "QUIT", "200 OK")
        ask(x, "LOGIN bn01", "200 OK")
        ask(y, "LOGIN bn02", "503 SERVER_BUSY")
        ask(us[1], "QUIT", "200 OK")
        ask(us[1], "QUIT", "200 OK")
        ask(y, "LOGIN bn02", "200 OK")
        ask(us[1], "LOGIN bn02", "503 SERVER_BUSY")


@group("concurrency")
@timeout(12)
def test_race_same_slot(ctx):
    """32 bệnh nhân cùng gửi BOOK D2 10:00: đúng 1 người được"""
    us = [patient(ctx, f"bn{i + 1:02d}", name=f"U{i}") for i in range(32)]
    for u in us:
        u.send("BOOK D2 10:00")
    got = [u.recv(2) for u in us]
    ok = sum(g == b"200 OK\n" for g in got)
    if ok != 1 or any(g not in (b"200 OK\n", b"409 SLOT_TAKEN\n") for g in got):
        raise Fail(WA, f"đúng 1 người phải đặt được, thực tế {ok}")


@group("concurrency")
@timeout(15)
def test_multi_address_random_vs_model(ctx):
    """40 địa chỉ, 1500 yêu cầu ngẫu nhiên xen kẽ (chờ từng phản hồi), so với mô hình"""
    rng = ctx.rng
    s = Sim(ctx)
    for _ in range(1500):
        s(f"A{rng.randrange(40)}", K.random_line(rng))


# ------------------------------ robust / stress ------------------------------

@group("robust")
def test_garbage_and_long(ctx):
    """Byte lạ, datagram dài 2000 byte, nhiều dấu thành phần: trả 400/403/404 theo luật, server vẫn sống"""
    s = Sim(ctx)
    s.run("A", ["\x01\x02", "LOGIN bn0\xe9", "SLOTS D\xff", "x" * 2000, "SLOTS " + "D" * 1990, "BOOK D1 " + "0" * 1900,
                "LOGIN bn01", "MINE"])
    ctx.expect_alive()


@group("robust")
def test_burst_from_one_client(ctx):
    """Một client gửi dồn 200 yêu cầu không chờ: nhận đủ 200 phản hồi đúng thứ tự"""
    rng = ctx.rng
    m = K.Model()
    u = ctx.udp("A")
    reqs = [K.random_line(rng) for _ in range(200)]
    for r in reqs:
        u.send(r)
    for r in reqs:
        want = m.run("A", r)
        got = u.recv(2)
        if got != want.encode():
            raise Fail(WA, f"gửi {r!r} mong đợi {want!r}, nhận được {got[:200]!r}")


@group("stress")
@timeout(25)
def test_long_random_vs_model(ctx):
    """5000 yêu cầu ngẫu nhiên từ 50 địa chỉ, so với mô hình"""
    rng = ctx.rng
    s = Sim(ctx)
    for _ in range(5000):
        s(f"A{rng.randrange(50)}", K.random_line(rng))
