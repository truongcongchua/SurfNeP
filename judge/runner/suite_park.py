"""Mô hình chuẩn của đề thi thử 8: Bãi đỗ xe qua TCP (mock-parking-tcp / mock-parking-client).
Không có lời chào; client nói trước. Tài khoản chỉ đăng nhập trên MỘT kết nối; mỗi tài khoản chiếm tối đa MỘT vị trí;
rời đi (QUIT hoặc mất kết nối) thì trả tài khoản và vị trí."""

USERS = [f"user{i:02d}" for i in range(1, 33)]
PASSWORD = "123456"
NSLOTS = 20

PING = ("LIST", "401 UNAUTHORIZED NOT_LOGGED_IN")
BUSY = "500 SERVER_ERROR SERVER_BUSY"


def parse_slot(s):
    """1–3 chữ số thập phân, giá trị 1..20 (cho phép số 0 đứng đầu); không hợp lệ -> None."""
    if not 1 <= len(s) <= 3 or any(c not in "0123456789" for c in s):
        return None
    v = int(s)
    return v if 1 <= v <= NSLOTS else None


def list_line(owner):
    return "200 OK " + ",".join(f"{i}:{'OCCUPIED' if i in owner else 'FREE'}" for i in range(1, NSLOTS + 1))


class Model:
    """Trạng thái bãi xe dùng chung mọi kết nối; conn["user"] là tài khoản đăng nhập của kết nối đó."""

    def __init__(self):
        self.online = set()  # tài khoản đang đăng nhập ở đâu đó
        self.owner = {}      # vị trí -> tài khoản
        self.slot_of = {}    # tài khoản -> vị trí

    def release(self, conn):
        u = conn.pop("user", None)
        if u:
            self.online.discard(u)
            s = self.slot_of.pop(u, None)
            if s:
                del self.owner[s]

    def run(self, conn, line):
        if line.endswith("\r"):
            line = line[:-1]
        w = [t for t in line.split(" ") if t]
        n, cmd = len(w), (w[0] if w else "")
        me = conn.get("user")
        if cmd == "LOGIN" and n == 3:
            if w[1] not in USERS or w[2] != PASSWORD:
                return ["401 UNAUTHORIZED BAD_CREDENTIALS"], False
            if me:
                return ["409 CONFLICT ALREADY_LOGGED_IN"], False
            if w[1] in self.online:
                return ["409 CONFLICT ACCOUNT_IN_USE"], False
            self.online.add(w[1])
            conn["user"] = w[1]
            return ["200 OK"], False
        if cmd == "LIST" and n == 1:
            if not me:
                return ["401 UNAUTHORIZED NOT_LOGGED_IN"], False
            return [list_line(self.owner)], False
        if cmd == "MY_SLOT" and n == 1:
            if not me:
                return ["401 UNAUTHORIZED NOT_LOGGED_IN"], False
            return [f"200 OK {self.slot_of.get(me, 'NONE')}"], False
        if cmd == "PARK" and n == 2:
            s = parse_slot(w[1])
            if s is None:
                return ["400 BAD_REQUEST"], False
            if not me:
                return ["401 UNAUTHORIZED NOT_LOGGED_IN"], False
            if me in self.slot_of:
                return ["409 CONFLICT ALREADY_PARKED"], False
            if s in self.owner:
                return ["409 CONFLICT SLOT_OCCUPIED"], False
            self.owner[s] = me
            self.slot_of[me] = s
            return [f"200 OK {s}"], False
        if cmd == "LEAVE" and n == 2:
            s = parse_slot(w[1])
            if s is None:
                return ["400 BAD_REQUEST"], False
            if not me:
                return ["401 UNAUTHORIZED NOT_LOGGED_IN"], False
            if s not in self.owner:
                return ["409 CONFLICT SLOT_FREE"], False
            if self.owner[s] != me:
                return ["409 CONFLICT NOT_YOUR_SLOT"], False
            del self.owner[s]
            del self.slot_of[me]
            return [f"200 OK {s}"], False
        if cmd == "QUIT" and n == 1:
            self.release(conn)
            return ["200 OK"], True
        return ["400 BAD_REQUEST"], False


def random_line(rng):
    r = rng.random()
    user = rng.choice(["user01", "user02", "user03", "user04", "user01", "user02", "user33", "user00"])
    slot = rng.choice(["1", "2", "3", "4", "5", "6", "1", "2", "20", "21", "0", "05", "005", "1000", "x", "-1"])
    if r < 0.2:
        return rng.choice([f"LOGIN {user} 123456", f"LOGIN {user} 123456", f"LOGIN {user} 12345",
                           f"LOGIN {user}", "LOGIN"])
    if r < 0.5:
        return f"PARK {slot}"
    if r < 0.68:
        return f"LEAVE {slot}"
    if r < 0.8:
        return "LIST"
    if r < 0.9:
        return "MY_SLOT"
    if r < 0.93:
        return "QUIT"
    return rng.choice(["", "HELLO", "list", "park 5", "LIST x", "MY_SLOT 1", "PARK", "PARK 1 2", "LEAVE", "QUIT now",
                       "LOGIN user01 123456 x", "MYSLOT"])
