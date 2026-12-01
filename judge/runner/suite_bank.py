"""Mô hình chuẩn của đề thi thử 5: Chuyển tiền qua TCP (mock-bank-tcp / mock-bank-client)."""

ACCOUNTS = [("1001", "1111", 5000000), ("1002", "2222", 3000000), ("1003", "3333", 1000000), ("1004", "4444", 0),
            ("1005", "5555", 200000)]
HISTORY_MAX = 10


def parse_amount(s):
    if not 1 <= len(s) <= 9 or any(c not in "0123456789" for c in s):
        return None
    v = int(s)
    return v if v >= 1 else None


class Model:
    """Số dư + lịch sử theo tài khoản (dùng chung mọi kết nối); conn["acc"] là tài khoản đã đăng nhập."""

    def __init__(self):
        self.pin = {a: p for a, p, _ in ACCOUNTS}
        self.bal = {a: b for a, _, b in ACCOUNTS}
        self.hist = {a: [] for a, _, _ in ACCOUNTS}  # mới nhất ở cuối

    def run(self, conn, line):
        if line.endswith("\r"):
            line = line[:-1]
        w = [t for t in line.split(" ") if t]
        n, cmd = len(w), (w[0] if w else "")
        me = conn.get("acc")
        if cmd == "LOGIN" and n == 3:
            if self.pin.get(w[1]) == w[2]:
                conn["acc"] = w[1]
                return ["200 OK"], False
            return ["403 INVALID_ACCOUNT"], False
        if cmd == "BALANCE" and n == 1:
            return (["401 NOT_LOGGED_IN"] if not me else [f"200 OK {self.bal[me]}"]), False
        if cmd == "TRANSFER" and n == 3:
            amt = parse_amount(w[2])
            if amt is None:
                return ["400 BAD_REQUEST"], False
            if not me:
                return ["401 NOT_LOGGED_IN"], False
            to = w[1]
            if to not in self.bal:
                return ["404 ACCOUNT_NOT_FOUND"], False
            if to == me:
                return ["409 SAME_ACCOUNT"], False
            if amt > self.bal[me]:
                return ["409 INSUFFICIENT_FUNDS"], False
            self.bal[me] -= amt
            self.bal[to] += amt
            self.hist[me].append(f"OUT|{to}|{amt}")
            self.hist[to].append(f"IN|{me}|{amt}")
            return [f"200 OK {self.bal[me]}"], False
        if cmd == "HISTORY" and n == 1:
            if not me:
                return ["401 NOT_LOGGED_IN"], False
            h = self.hist[me][::-1][:HISTORY_MAX]
            return [f"200 OK {len(h)}"] + h, False
        if cmd == "QUIT" and n == 1:
            return ["200 OK"], True
        return ["400 BAD_REQUEST"], False


def random_line(rng):
    r = rng.random()
    acc = rng.choice(["1001", "1002", "1003", "1004", "1005", "1006", "100", "10011", "abcd", "1001"])
    amt = rng.choice(["1", "100", "50000", "200000", "1000000", "3000000", "5000000", "0", "-5", "1x", "999999999",
                      "1000000000", "007", "200001"])
    if r < 0.18:
        a, p, _ = rng.choice(ACCOUNTS)
        return rng.choice([f"LOGIN {a} {p}", f"LOGIN {a} {p}", f"LOGIN {a} 0000", f"LOGIN 9999 {p}", f"LOGIN {a}"])
    if r < 0.6:
        return f"TRANSFER {acc} {amt}"
    if r < 0.72:
        return "BALANCE"
    if r < 0.84:
        return "HISTORY"
    if r < 0.88:
        return "QUIT"
    return rng.choice(["", "HELLO", "balance", "BALANCE x", "HISTORY 1", "TRANSFER", "TRANSFER 1002",
                       "TRANSFER 1002 5 6", "LOGIN", "LOGIN 1001 1111 x", "QUIT now", "transfer 1002 1"])
