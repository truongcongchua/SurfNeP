"""Mô hình chuẩn của đề thi thử 9: Cổng thanh toán đơn hàng (order-state-engine / mock-payment-tcp / mock-payment-client).
Viết độc lập với mọi solution.c. `Orders` là phần nghiệp vụ dùng chung (không biết đăng nhập là gì); `Model` thêm
LOGIN/QUIT và quy tắc "mỗi tài khoản một kết nối" cho bản TCP."""

CUSTOMERS = [f"user{i:02d}" for i in range(1, 33)]
PASSWORD = "123456"
BANK, BANK_PASSWORD = "bank", "bank123"
ACCOUNTS = {**{u: PASSWORD for u in CUSTOMERS}, BANK: BANK_PASSWORD}

PING = ("LIST", "401 UNAUTHORIZED NOT_LOGGED_IN")
BUSY = "500 SERVER_ERROR SERVER_BUSY"
BAD = "400 BAD_REQUEST"
NOT_LOGGED = "401 UNAUTHORIZED NOT_LOGGED_IN"
FORBIDDEN = "401 UNAUTHORIZED FORBIDDEN"


def parse_amount(s):
    """1–9 chữ số thập phân, giá trị >= 1 (cho phép số 0 đứng đầu). Không hợp lệ -> None."""
    if not 1 <= len(s) <= 9 or any(c not in "0123456789" for c in s):
        return None
    v = int(s)
    return v if v >= 1 else None


def parse_code(s):
    """'ORD' + đúng 4 chữ số -> chỉ số 1..9999 (ORD0000 -> 0, hợp lệ cú pháp nhưng không có đơn). Sai cú pháp -> None."""
    if len(s) != 7 or s[:3] != "ORD" or any(c not in "0123456789" for c in s[3:]):
        return None
    return int(s[3:])


def code_of(n):
    return f"ORD{n:04d}"


class Orders:
    """Đơn hàng dùng chung mọi kết nối. run(who, w) với who là tên tài khoản đã đăng nhập, w là các thành phần của lệnh."""

    def __init__(self):
        self.orders = []  # mỗi đơn: [chủ, số tiền, trạng thái]

    def run(self, who, w, need_login=False):
        n, cmd = len(w), (w[0] if w else "")
        bank = who == BANK
        # --- 400: cú pháp ---
        if cmd == "ORDER" and n == 2:
            if parse_amount(w[1]) is None:
                return BAD
        elif cmd in ("STATUS", "CANCEL") and n == 2:
            if parse_code(w[1]) is None:
                return BAD
        elif cmd == "LIST" and n == 1:
            pass
        elif cmd == "CONFIRM" and n == 4:
            if parse_code(w[1]) is None or parse_amount(w[2]) is None or w[3] not in ("SUCCESS", "FAIL"):
                return BAD
        else:
            return BAD
        # --- 401 ---
        if who is None:
            return NOT_LOGGED
        if cmd == "CONFIRM":
            if not bank:
                return FORBIDDEN
        elif cmd != "STATUS" and bank:
            return FORBIDDEN
        # --- nghiệp vụ ---
        if cmd == "ORDER":
            self.orders.append([who, parse_amount(w[1]), "PENDING"])
            return f"200 OK {code_of(len(self.orders))}"
        if cmd == "LIST":
            mine = [f"{code_of(i + 1)}:{o[2]}" for i, o in enumerate(self.orders) if o[0] == who]
            return "200 OK " + (",".join(mine) if mine else "NONE")
        k = parse_code(w[1])
        if not 1 <= k <= len(self.orders):
            return "409 CONFLICT ORDER_NOT_FOUND"
        o = self.orders[k - 1]
        code = code_of(k)
        if cmd == "STATUS":
            if not bank and o[0] != who:
                return "409 CONFLICT NOT_YOUR_ORDER"
            return f"200 OK {code} {o[2]} {o[1]}"
        if cmd == "CANCEL":
            if o[0] != who:
                return "409 CONFLICT NOT_YOUR_ORDER"
            if o[2] != "PENDING":
                return "409 CONFLICT ALREADY_FINAL"
            o[2] = "CANCELLED"
            return f"200 OK {code} CANCELLED"
        # CONFIRM
        if parse_amount(w[2]) != o[1]:
            return "409 CONFLICT AMOUNT_MISMATCH"
        result = "PAID" if w[3] == "SUCCESS" else "FAILED"
        if o[2] == "PENDING":
            o[2] = result
            return f"200 OK {code} {result}"
        if o[2] == result:
            return f"200 OK {code} {result} ALREADY"
        return "409 CONFLICT ALREADY_FINAL"


def engine_lines(lines):
    """order-state-engine: mỗi dòng '<ai> <lệnh...>' -> một dòng phản hồi."""
    o = Orders()
    out = []
    for ln in lines:
        if ln.endswith("\r"):
            ln = ln[:-1]
        w = [t for t in ln.split(" ") if t]
        if not w or w[0] not in ACCOUNTS or len(w) < 2:
            out.append(BAD)
            continue
        out.append(o.run(w[0], w[1:]))
    return out


class Model:
    """Bản TCP: Orders + đăng nhập theo từng kết nối (conn['user']); mỗi tài khoản chỉ đăng nhập trên một kết nối."""

    def __init__(self):
        self.o = Orders()
        self.online = set()

    def release(self, conn):
        u = conn.pop("user", None)
        if u:
            self.online.discard(u)

    def run(self, conn, line):
        if line.endswith("\r"):
            line = line[:-1]
        w = [t for t in line.split(" ") if t]
        n, cmd = len(w), (w[0] if w else "")
        me = conn.get("user")
        if cmd == "LOGIN" and n == 3:
            if ACCOUNTS.get(w[1]) != w[2]:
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
        return [self.o.run(me, w)], False


CODES = ["ORD0001", "ORD0002", "ORD0003", "ORD0004", "ORD0005", "ORD0001", "ORD0002", "ORD0000", "ORD0099", "ORD1",
         "ord0001", "ORD00001", "ORD000x", "X0001"]
AMOUNTS = ["1000", "2000", "3000", "50000", "1000", "2000", "0", "01000", "x", "-5", "1000000000"]


def random_line(rng):
    r = rng.random()
    who = rng.choice(["user01", "user02", "user03", "bank", "bank", "user01", "user33", "bnak"])
    code = rng.choice(CODES)
    if r < 0.18:
        pw = BANK_PASSWORD if who == BANK else PASSWORD
        return rng.choice([f"LOGIN {who} {pw}", f"LOGIN {who} {pw}", f"LOGIN {who} wrong", f"LOGIN {who}", "LOGIN"])
    if r < 0.38:
        return f"ORDER {rng.choice(AMOUNTS)}"
    if r < 0.5:
        return f"STATUS {code}"
    if r < 0.58:
        return "LIST"
    if r < 0.66:
        return f"CANCEL {code}"
    if r < 0.88:
        return f"CONFIRM {code} {rng.choice(AMOUNTS)} {rng.choice(['SUCCESS', 'FAIL', 'SUCCESS', 'FAIL', 'OK', 'success'])}"
    if r < 0.91:
        return "QUIT"
    return rng.choice(["", "HELLO", "list", "LIST x", "STATUS", "STATUS ORD0001 x", "ORDER", "ORDER 1 2", "CONFIRM ORD0001",
                       "CONFIRM ORD0001 1000", "CANCEL", "QUIT now", "LOGIN user01 123456 x", "order 100"])


def engine_random_line(rng):
    who = rng.choice(["user01", "user02", "user03", "bank", "bank", "user01", "user32"])
    cmd = random_line(rng)
    while cmd.startswith("LOGIN") or cmd == "QUIT":
        cmd = random_line(rng)
    if rng.random() < 0.03:
        return rng.choice(["", "user01", "user33 LIST", "bank", "USER01 LIST", "nobody ORDER 5"])
    return f"{who} {cmd}"
