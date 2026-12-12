"""Thư viện test cho nhóm bài "Dự án" (proj-*): giao thức dòng của project đặt vé máy bay (docs/protocol.md).

Một dòng yêu cầu: LỆNH|<id>|trường...; phản hồi: RES|<id>|<mã>|<text>|trường...; ROW|<id>|...; PUSH|<loại>|...
`text` (mô tả cho người đọc) không bao giờ được so sánh; chỉ so id, mã và các trường sau text.
"""
import re
import time

from njlib import WA, Fail

UNIX = re.compile(r"\d{9,11}")
HEX32 = re.compile(r"[0-9a-f]{32}")
INT = re.compile(r"\d+")
ANY = None
REST = Ellipsis   # đặt cuối danh sách mẫu: cho phép thêm trường


def enc(x):
    """Thoát ký tự theo protocol.md mục 3 (%, |, byte điều khiển); UTF-8 giữ nguyên."""
    b = x if isinstance(x, bytes) else str(x).encode("utf-8")
    out = bytearray()
    for c in b:
        if c in (0x25, 0x7C) or c < 0x20 or c == 0x7F:
            out += b"%%%02X" % c
        else:
            out.append(c)
    return bytes(out).decode("utf-8")


def dec(s):
    raw = s.encode("utf-8")
    out, i = bytearray(), 0
    while i < len(raw):
        if raw[i] == 0x25:
            out.append(int(raw[i + 1:i + 3].decode(), 16))
            i += 3
        else:
            out.append(raw[i])
            i += 1
    return out.decode("utf-8", "replace")


def split_line(line):
    return [dec(f) for f in line.split("|")]


def fmt(fields):
    return "|".join(enc(f) for f in fields)


def match_one(got, want):
    if want is None:
        return True
    if isinstance(want, re.Pattern):
        return want.fullmatch(got) is not None
    if callable(want):
        return bool(want(got))
    return got == str(want)


def match_fields(got, want):
    """want: danh sách mẫu (chuỗi/số = bằng nhau, regex, None = bất kỳ, hàm); kết thúc bằng REST thì cho phép dư."""
    open_end = bool(want) and want[-1] is Ellipsis
    want = [w for w in want if w is not Ellipsis]
    if len(got) < len(want) or (len(got) > len(want) and not open_end):
        return False
    return all(match_one(g, w) for g, w in zip(got, want))


def show_pattern(want):
    return [("*" if w is None else "..." if w is Ellipsis else getattr(w, "pattern", getattr(w, "__name__", w))) for w in want]


class PC:
    """Một kết nối nói giao thức dòng. Tự đánh request id từ 1."""

    def __init__(self, conn):
        self.c = conn
        self.n = 0
        self.name = conn.name
        try:
            self.port = conn.sock.getsockname()[1]   # cổng phía client (để đối chiếu với log của server)
        except OSError:
            self.port = 0

    # ---- gửi ----
    def send(self, command, *fields, id=None):
        if id is None:
            self.n += 1
            id = self.n
        self.c.send_line(fmt([command, str(id), *fields]))
        return str(id)

    def raw(self, text):
        self.c.send(text)

    # ---- nhận ----
    def read(self, timeout=1.5, expecting=None):
        line = self.c.recv_line(timeout, expecting=expecting)
        try:
            return split_line(line)
        except (ValueError, IndexError):
            raise Fail(WA, f"{self.name}: dòng không đúng định dạng giao thức: {line!r}")

    def expect(self, id, code, *want, timeout=1.5):
        """Dòng kế tiếp phải là RES|<id>|<code>|<text>|<want...> (không so text). Trả các trường sau text."""
        shown = f"RES|{id}|{code}|…" + "".join("|" + str(x) for x in show_pattern(want))
        f = self.read(timeout, expecting=shown)
        if len(f) < 4 or f[0] != "RES":
            raise Fail(WA, f"{self.name}: mong đợi {shown}, nhận được {fmt(f)!r}")
        if f[1] != str(id) or f[2] != str(code):
            raise Fail(WA, f"{self.name}: mong đợi RES|{id}|{code}, nhận được RES|{f[1]}|{f[2]}|{f[3]}")
        if not match_fields(f[4:], list(want)):
            raise Fail(WA, f"{self.name}: RES|{id}|{code} có các trường {f[4:]!r}, mong đợi {show_pattern(want)!r}")
        return f[4:]

    def expect_any(self, id, code, timeout=1.5):
        return self.expect(id, code, REST, timeout=timeout)

    def call(self, command, *fields, code=100, want=None, timeout=1.5):
        """Gửi một lệnh rồi đọc đúng một phản hồi một dòng. want=None: không kiểm tra các trường sau text."""
        id = self.send(command, *fields)
        return self.expect_any(id, code, timeout) if want is None else self.expect(id, code, *want, timeout=timeout)

    def expect_push(self, kind, *want, timeout=1.5):
        f = self.read(timeout, expecting=f"PUSH|{kind}|…")
        if f[0] != "PUSH" or len(f) < 2 or f[1] != kind:
            raise Fail(WA, f"{self.name}: mong đợi PUSH|{kind}, nhận được {fmt(f)!r}")
        if not match_fields(f[2:], list(want)):
            raise Fail(WA, f"{self.name}: PUSH|{kind} có các trường {f[2:]!r}, mong đợi {show_pattern(want)!r}")
        return f[2:]

    def expect_rows(self, id, n, timeout=1.5):
        rows = []
        for _ in range(n):
            f = self.read(timeout, expecting=f"ROW|{id}|…")
            if f[0] != "ROW" or f[1] != str(id):
                raise Fail(WA, f"{self.name}: mong đợi ROW|{id}|…, nhận được {fmt(f)!r}")
            rows.append(f[2:])
        return rows

    def call_list(self, command, *fields, code=101, timeout=1.5):
        """Gửi lệnh trả 101: trả (các trường sau text của dòng RES, danh sách các ROW)."""
        id = self.send(command, *fields)
        head = self.expect_any(id, code, timeout)
        n = int(head[0]) if head and head[0].isdigit() else 0
        return head, self.expect_rows(id, n, timeout)

    def expect_closed(self, timeout=1.5):
        self.c.expect_closed(timeout)

    def expect_silence(self, duration=0.3):
        self.c.expect_silence(duration)

    def close(self):
        self.c.close()


def hello(ctx, name=None, version="1", client_name="judge"):
    """Kết nối và HELLO thành công; trả PC ở trạng thái READY."""
    pc = PC(ctx.connect(name=name))
    pc.call("HELLO", version, client_name, want=["1.0", UNIX, INT])
    return pc


def connect(ctx, name=None):
    return PC(ctx.connect(name=name))


def near_now(got, slack=5):
    return got.isdigit() and abs(int(got) - time.time()) <= slack
