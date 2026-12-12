"""Mô hình chuẩn của giữ ghế có hạn (seat-hold-engine, stdio, thời gian cho sẵn trong dữ liệu / mock-seat-hold-tcp, server
thật với đồng hồ thật). Viết độc lập với mọi solution.c.

Chuyến bay cố định:
  VN101: 1A 1B 1C 2A 2B 2C 3A 3B 3C
  VJ202: 1A 1B 2A 2B
"""

FLIGHTS = {
    "VN101": [f"{r}{c}" for r in "123" for c in "ABC"],
    "VJ202": [f"{r}{c}" for r in "12" for c in "AB"],
}
CUSTOMERS = [f"user{i:02d}" for i in range(1, 33)]
PASSWORD = "123456"
MAX_PENDING = 2

BAD = "400 BAD_REQUEST"
NOT_LOGGED = "401 UNAUTHORIZED NOT_LOGGED_IN"
PING = ("SEATS VN101", NOT_LOGGED)
BUSY = "500 SERVER_ERROR SERVER_BUSY"
ALL_VN101 = "200 OK " + ",".join(FLIGHTS["VN101"])
ALL_VJ202 = "200 OK " + ",".join(FLIGHTS["VJ202"])


def parse_seat_list(s):
    """1–4 ghế 'chữ số 1-9 + chữ in hoa A-Z' cách nhau dấu phẩy, không trùng, không rỗng. Sai -> None."""
    parts = s.split(",")
    if not 1 <= len(parts) <= 4:
        return None
    for p in parts:
        if len(p) != 2 or p[0] not in "123456789" or not ("A" <= p[1] <= "Z"):
            return None
    if len(set(parts)) != len(parts):
        return None
    return parts


def parse_hold_id(s):
    """'H' + 1–5 chữ số, không có số 0 đứng đầu (H0 sai). Sai -> None."""
    if not 2 <= len(s) <= 6 or s[0] != "H" or any(c not in "0123456789" for c in s[1:]) or s[1] == "0":
        return None
    return int(s[1:])


class Holds:
    """Trạng thái giữ ghế dùng chung. T: số giây giữ chỗ. run(who, now, w) -> dòng phản hồi (who đã đăng nhập)."""

    def __init__(self, T):
        self.T = T
        self.holds = {}  # id -> dict(user, flight, seats, state, expire)
        self.next_id = 1

    def sweep(self, now):
        for h in self.holds.values():
            if h["state"] == "HELD" and h["expire"] <= now:
                h["state"] = "EXPIRED"

    def drop_user(self, who):
        """Client rời đi: các lượt giữ chưa trả tiền của họ biến mất (lượt đã trả và đã hết hạn giữ nguyên)."""
        for hid in [i for i, h in self.holds.items() if h["user"] == who and h["state"] == "HELD"]:
            del self.holds[hid]

    def taken(self, flight):
        s = set()
        for h in self.holds.values():
            if h["flight"] == flight and h["state"] in ("HELD", "PAID"):
                s.update(h["seats"])
        return s

    def run(self, who, now, w, logged_in=True):
        self.sweep(now)
        n, cmd = len(w), (w[0] if w else "")
        # --- 400 ---
        if cmd == "SEATS" and n == 2:
            pass
        elif cmd == "HOLD" and n == 3:
            seats = parse_seat_list(w[2])
            if seats is None:
                return BAD
        elif cmd in ("PAY", "RELEASE") and n == 2:
            if parse_hold_id(w[1]) is None:
                return BAD
        elif cmd == "MYHOLDS" and n == 1:
            pass
        else:
            return BAD
        if not logged_in:
            return NOT_LOGGED
        if cmd == "SEATS":
            if w[1] not in FLIGHTS:
                return "409 CONFLICT FLIGHT_NOT_FOUND"
            free = [s for s in FLIGHTS[w[1]] if s not in self.taken(w[1])]
            return "200 OK " + (",".join(free) if free else "NONE")
        if cmd == "MYHOLDS":
            mine = [f"H{i}:{h['state']}" for i, h in sorted(self.holds.items()) if h["user"] == who]
            return "200 OK " + (",".join(mine) if mine else "NONE")
        if cmd == "HOLD":
            if w[1] not in FLIGHTS:
                return "409 CONFLICT FLIGHT_NOT_FOUND"
            if any(s not in FLIGHTS[w[1]] for s in seats):
                return "409 CONFLICT SEAT_NOT_FOUND"
            if sum(1 for h in self.holds.values() if h["user"] == who and h["state"] == "HELD") >= MAX_PENDING:
                return "409 CONFLICT TOO_MANY_HOLDS"
            if any(s in self.taken(w[1]) for s in seats):
                return "409 CONFLICT SEAT_UNAVAILABLE"
            hid = self.next_id
            self.next_id += 1
            self.holds[hid] = dict(user=who, flight=w[1], seats=seats, state="HELD", expire=now + self.T)
            return f"200 OK H{hid}"
        hid = parse_hold_id(w[1])
        h = self.holds.get(hid)
        if h is None or h["user"] != who:
            return "409 CONFLICT HOLD_NOT_FOUND"
        if h["state"] == "PAID":
            return "409 CONFLICT ALREADY_PAID"
        if h["state"] == "EXPIRED":
            return "409 CONFLICT HOLD_EXPIRED"
        if cmd == "PAY":
            h["state"] = "PAID"
            return f"200 OK H{hid} PAID"
        del self.holds[hid]
        return f"200 OK H{hid}"


def engine_lines(lines):
    """seat-hold-engine: dòng đầu là T; mỗi dòng sau '<t> <user> <lệnh...>' -> một dòng phản hồi."""
    if not lines:
        return []
    T = int(lines[0].strip())
    h = Holds(T)
    out = []
    for ln in lines[1:]:
        if ln.endswith("\r"):
            ln = ln[:-1]
        w = [t for t in ln.split(" ") if t]
        if not w or not (1 <= len(w[0]) <= 10 and all(c in "0123456789" for c in w[0])):
            out.append(BAD)  # không có mốc thời gian hợp lệ: không biết "bây giờ" nên không nhả gì
            continue
        now = int(w[0])
        h.sweep(now)
        if len(w) < 3 or w[1] not in CUSTOMERS:
            out.append(BAD)
            continue
        out.append(h.run(w[1], now, w[2:]))
    return out


class Model:
    """Bản TCP, không bao giờ hết hạn (bộ chấm chạy mô hình này với T = 3600 và các phiên ngắn)."""

    def __init__(self, T=3600):
        self.h = Holds(T)
        self.online = set()

    def release(self, conn):
        u = conn.pop("user", None)
        if u:
            self.online.discard(u)
            self.h.drop_user(u)

    def run(self, conn, line):
        if line.endswith("\r"):
            line = line[:-1]
        w = [t for t in line.split(" ") if t]
        n, cmd = len(w), (w[0] if w else "")
        me = conn.get("user")
        if cmd == "LOGIN" and n == 3:
            if w[1] not in CUSTOMERS or w[2] != PASSWORD:
                return ["401 UNAUTHORIZED BAD_CREDENTIALS"], False
            if me:
                return ["409 CONFLICT ALREADY_LOGGED_IN"], False
            if w[1] in self.online:
                return ["409 CONFLICT ACCOUNT_IN_USE"], False
            self.online.add(w[1])
            conn["user"] = w[1]
            return ["200 OK"], False
        if cmd == "QUIT" and n == 1:
            self.release(conn)
            return ["200 OK"], True
        return [self.h.run(me, 0, w, logged_in=bool(me))], False


SEATS_POOL = ["1A", "1B", "1C", "2A", "2B", "2C", "3A", "3B", "3C", "9Z", "3D", "4A", "1a", "A1", "11", "0A", "1", "1AB", ""]
FLIGHT_POOL = ["VN101", "VN101", "VN101", "VJ202", "VJ202", "XX999", "vn101", "VN10"]


def random_seat_list(rng):
    k = rng.choice([1, 1, 1, 2, 2, 3, 4, 5, 0])
    items = [rng.choice(SEATS_POOL) for _ in range(k)]
    if rng.random() < 0.05 and items:
        items.append(items[0])
    return ",".join(items)


def random_line(rng):
    r = rng.random()
    who = rng.choice(["user01", "user02", "user03", "user04", "user01", "user02", "user33", "user00"])
    hid = rng.choice(["H1", "H2", "H3", "H4", "H5", "H1", "H2", "H0", "H01", "H99999", "H100000", "h1", "H", "1", "Hx"])
    if r < 0.14:
        return rng.choice([f"LOGIN {who} 123456", f"LOGIN {who} 123456", f"LOGIN {who} 12345", f"LOGIN {who}", "LOGIN"])
    if r < 0.3:
        return f"SEATS {rng.choice(FLIGHT_POOL)}"
    if r < 0.58:
        return f"HOLD {rng.choice(FLIGHT_POOL)} {random_seat_list(rng)}"
    if r < 0.7:
        return f"PAY {hid}"
    if r < 0.8:
        return f"RELEASE {hid}"
    if r < 0.9:
        return "MYHOLDS"
    if r < 0.93:
        return "QUIT"
    return rng.choice(["", "HELLO", "seats VN101", "SEATS", "SEATS VN101 x", "HOLD", "HOLD VN101", "HOLD VN101 1A 1B", "PAY", "PAY H1 x",
                       "RELEASE", "MYHOLDS x", "QUIT now", "LOGIN user01 123456 x", "HOLD VN101 1A,"])


def engine_random_lines(rng, count, T, step_max=None):
    """Sinh một dòng đầu T và `count` dòng '<t> <user> <lệnh>' với t tăng dần, cố ý đi qua các mốc hết hạn."""
    step_max = step_max or max(1, T)
    t = rng.randint(0, 5)
    lines = [str(T)]
    for _ in range(count):
        t += rng.choice([0, 0, 0, 1, 1, rng.randint(0, step_max), T - 1 if T > 1 else 0, T, T + 1])
        user = rng.choice(["user01", "user02", "user03", "user01", "user02", "user32"])
        cmd = random_line(rng)
        while cmd.startswith("LOGIN") or cmd == "QUIT":
            cmd = random_line(rng)
        if rng.random() < 0.03:
            lines.append(f"{t} {rng.choice(['user33', 'bank', '', 'USER01'])} {cmd}".replace("  ", " "))
        else:
            lines.append(f"{t} {user} {cmd}")
    return lines
