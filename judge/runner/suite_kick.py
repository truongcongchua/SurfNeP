"""Mô hình chuẩn của đề thi thử 11: phiên đăng nhập duy nhất, đăng nhập nơi mới thì đẩy phiên cũ ra (mock-kick-session).
Không có lời chào; mọi tài khoản user01..user32 / 123456; tối đa 32 client.

Một kết nối là dict `conn`: conn['user'] (tên đăng nhập hoặc None), conn['inbox'] (các dòng server CHỦ ĐỘNG gửi cho kết nối này mà
bộ chấm chưa đọc), conn['closed'] (server đã đóng kết nối này, ví dụ vì bị đẩy ra)."""

USERS = [f"user{i:02d}" for i in range(1, 33)]
PASSWORD = "123456"
PING = ("WHOAMI", "401 UNAUTHORIZED NOT_LOGGED_IN")
BUSY = "500 SERVER_ERROR SERVER_BUSY"
BAD = "400 BAD_REQUEST"
NOT_LOGGED = "401 UNAUTHORIZED NOT_LOGGED_IN"
KICKED = "409 CONFLICT KICKED"
MAX_TEXT = 200


class Model:
    def __init__(self):
        self.owner = {}  # tên đăng nhập -> conn đang giữ phiên

    def release(self, conn):
        u = conn.get("user")
        if u and self.owner.get(u) is conn:
            del self.owner[u]
        conn["user"] = None

    def run(self, conn, line):
        """Trả về (các dòng phản hồi cho kết nối này, có đóng sau phản hồi không). Tin gửi cho kết nối khác nằm trong conn['inbox'] của chúng."""
        conn.setdefault("inbox", [])
        if line.endswith("\r"):
            line = line[:-1]
        me = conn.get("user")
        if line.startswith("SAY ") and len(line) > 4 or line == "SAY" or line == "SAY ":
            text = line[4:]
            if not text or len(text.encode("utf-8")) > MAX_TEXT:
                return [BAD], False
            if not me:
                return [NOT_LOGGED], False
            n = 0
            for other in self.owner.values():
                if other is not conn:
                    other["inbox"].append(f"200 OK MSG {me} {text}")
                    n += 1
            return [f"200 OK {n}"], False
        w = [t for t in line.split(" ") if t]
        n, cmd = len(w), (w[0] if w else "")
        if cmd == "LOGIN" and n == 3:
            if w[1] not in USERS or w[2] != PASSWORD:
                return ["401 UNAUTHORIZED BAD_CREDENTIALS"], False
            if me:
                return ["409 CONFLICT ALREADY_LOGGED_IN"], False
            old = self.owner.get(w[1])
            if old is not None:
                old["inbox"].append(KICKED)
                old["closed"] = True
                old["user"] = None
            self.owner[w[1]] = conn
            conn["user"] = w[1]
            return ["200 OK"], False
        if cmd == "WHOAMI" and n == 1:
            return ([f"200 OK {me}"] if me else [NOT_LOGGED]), False
        if cmd == "QUIT" and n == 1:
            self.release(conn)
            return ["200 OK"], True
        return [BAD], False


TEXTS = ["hello", "hi there", "  two spaces", "trailing ", "a|b%c", "x" * 200, "x" * 201, "tiếng Việt có dấu", ""]


def random_line(rng):
    r = rng.random()
    who = rng.choice(["user01", "user02", "user03", "user01", "user02", "user33", "user00"])
    if r < 0.3:
        return rng.choice([f"LOGIN {who} 123456", f"LOGIN {who} 123456", f"LOGIN {who} 12345", f"LOGIN {who}", "LOGIN"])
    if r < 0.45:
        return "WHOAMI"
    if r < 0.8:
        return "SAY " + rng.choice(TEXTS)
    if r < 0.86:
        return "QUIT"
    return rng.choice(["", "HELLO", "whoami", "WHOAMI x", "SAY", "SAYX hi", "say hi", "SAY\thi", "QUIT now", "LOGIN user01 123456 x"])
