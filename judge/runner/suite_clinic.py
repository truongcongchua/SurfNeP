"""Mô hình chuẩn của đề thi thử 7: Đặt lịch khám qua UDP (mock-clinic-udp / mock-clinic-client).
Phiên đăng nhập gắn với ĐỊA CHỈ (IP, cổng) của người gửi; lịch khám gắn với BỆNH NHÂN."""

DOCTORS = ["D1", "D2", "D3"]
TIMES = [f"{h:02d}:{m:02d}" for h in range(8, 12) for m in (0, 30)]  # 08:00 .. 11:30
PATIENTS = [f"bn{i:02d}" for i in range(1, 33)]
MAX_SESSIONS = 32


def valid_patient(s):
    return len(s) == 4 and s[:2] == "bn" and all(c in "0123456789" for c in s[2:]) and 1 <= int(s[2:]) <= 32


def time_format_ok(s):
    return len(s) == 5 and s[2] == ":" and all(c in "0123456789" for c in s[:2] + s[3:])


def strip_request(data):
    if data.endswith("\n"):
        data = data[:-1]
    if data.endswith("\r"):
        data = data[:-1]
    return data


class Model:
    def __init__(self):
        self.sessions = {}  # địa chỉ -> bệnh nhân
        self.owner = {}     # (bác sĩ, giờ) -> bệnh nhân

    def run(self, addr, data):
        """data: nội dung datagram (str). Trả về nội dung datagram phản hồi (str, kết thúc bằng '\\n')."""
        return "".join(x + "\n" for x in self.lines(addr, strip_request(data)))

    def lines(self, addr, line):
        w = [t for t in line.split(" ") if t]
        n, cmd = len(w), (w[0] if w else "")
        me = self.sessions.get(addr)
        if cmd == "LOGIN" and n == 2:
            if not valid_patient(w[1]):
                return ["403 INVALID_ACCOUNT"]
            if addr not in self.sessions and len(self.sessions) >= MAX_SESSIONS:
                return ["503 SERVER_BUSY"]
            self.sessions[addr] = w[1]
            return ["200 OK"]
        if cmd == "SLOTS" and n == 2:
            if w[1] not in DOCTORS:
                return ["404 DOCTOR_NOT_FOUND"]
            return ["200 OK"] + [t for t in TIMES if (w[1], t) not in self.owner] + ["END"]
        if cmd in ("BOOK", "CANCEL") and n == 3:
            d, t = w[1], w[2]
            if not time_format_ok(t):
                return ["400 BAD_REQUEST"]
            if not me:
                return ["401 NOT_LOGGED_IN"]
            if d not in DOCTORS:
                return ["404 DOCTOR_NOT_FOUND"]
            if t not in TIMES:
                return ["404 SLOT_NOT_FOUND"]
            if cmd == "BOOK":
                if any(dd == d and p == me for (dd, _), p in self.owner.items()):
                    return ["409 ALREADY_BOOKED"]
                if (d, t) in self.owner:
                    return ["409 SLOT_TAKEN"]
                self.owner[(d, t)] = me
                return ["200 OK"]
            if self.owner.get((d, t)) != me:
                return ["403 NOT_YOURS"]
            del self.owner[(d, t)]
            return ["200 OK"]
        if cmd == "MINE" and n == 1:
            if not me:
                return ["401 NOT_LOGGED_IN"]
            mine = sorted((d, t) for (d, t), p in self.owner.items() if p == me)
            return ["200 OK"] + [f"{d}|{t}" for d, t in mine] + ["END"]
        if cmd == "QUIT" and n == 1:
            self.sessions.pop(addr, None)
            return ["200 OK"]
        return ["400 BAD_REQUEST"]


def random_line(rng):
    r = rng.random()
    d = rng.choice(["D1", "D2", "D3", "D1", "D4", "d1", "D"])
    t = rng.choice(TIMES + TIMES + ["08:15", "12:00", "07:30", "8:00", "08-00", "0800", "aa:bb", "11:30"])
    if r < 0.15:
        return "LOGIN " + rng.choice(PATIENTS[:6] + ["bn00", "bn33", "BN01", "bn1"])
    if r < 0.45:
        return f"BOOK {d} {t}"
    if r < 0.6:
        return f"CANCEL {d} {t}"
    if r < 0.7:
        return "MINE"
    if r < 0.82:
        return f"SLOTS {d}"
    if r < 0.85:
        return "QUIT"
    return rng.choice(["", "HELLO", "SLOTS", "SLOTS D1 x", "BOOK D1", "BOOK D1 08:00 x", "CANCEL", "MINE x", "mine",
                       "book D1 08:00", "LOGIN", "LOGIN bn01 x", "QUIT now"])
