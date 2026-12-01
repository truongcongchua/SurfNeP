"""Mô hình chuẩn của giao thức đặt hàng (đề thi thử TCP Socket cơ bản): dùng chung cho order-engine (stdio),
mock-order-tcp (server) và mock-order-client (client). Viết độc lập với mọi solution.c."""

PRODUCTS = [("P01", "Mouse", 100000, 10), ("P02", "Keyboard", 200000, 20), ("P03", "Monitor", 2000000, 5)]
MAX_CLIENTS = 32
USERS = [f"user{i:02d}" for i in range(1, 33)]


def valid_user(s):
    return (len(s) == 6 and s[:4] == "user" and all(c in "0123456789" for c in s[4:]) and 1 <= int(s[4:]) <= 32)


def parse_qty(s):
    """Số lượng hợp lệ: 1–9 chữ số thập phân, giá trị >= 1 (cho phép số 0 đứng đầu). Không hợp lệ -> None."""
    if not 1 <= len(s) <= 9 or any(c not in "0123456789" for c in s):
        return None
    v = int(s)
    return v if v >= 1 else None


def list_lines(stock):
    return ["200 OK"] + [f"{pid}|{name}|{price}|{stock[pid]}" for pid, name, price, _ in PRODUCTS] + ["END"]


class Model:
    """Kho dùng chung (self.stock) + trạng thái đăng nhập riêng cho từng kết nối (dict conn)."""

    def __init__(self):
        self.stock = {pid: st for pid, _, _, st in PRODUCTS}
        self.price = {pid: pr for pid, _, pr, _ in PRODUCTS}

    def run(self, conn, line):
        """Trả về (danh sách dòng phản hồi, có đóng kết nối sau phản hồi không)."""
        if line.endswith("\r"):
            line = line[:-1]
        w = [t for t in line.split(" ") if t]
        n, cmd = len(w), (w[0] if w else "")
        if cmd == "LOGIN" and n == 2:
            if valid_user(w[1]):
                conn["user"] = w[1]
                return ["200 OK"], False
            return ["403 INVALID_ACCOUNT"], False
        if cmd == "LIST" and n == 1:
            if not conn.get("user"):
                return ["401 NOT_LOGGED_IN"], False
            return list_lines(self.stock), False
        if cmd == "ORDER" and n == 3:
            q = parse_qty(w[2])
            if q is None:
                return ["400 BAD_REQUEST"], False
            if not conn.get("user"):
                return ["401 NOT_LOGGED_IN"], False
            if w[1] not in self.stock:
                return ["404 PRODUCT_NOT_FOUND"], False
            if q > self.stock[w[1]]:
                return ["409 INSUFFICIENT_STOCK"], False
            self.stock[w[1]] -= q
            return [f"200 OK {q * self.price[w[1]]}"], False
        if cmd == "QUIT" and n == 1:
            return ["200 OK"], True
        return ["400 BAD_REQUEST"], False


def random_line(rng):
    """Một dòng lệnh ngẫu nhiên: đa số hợp lệ, xen các lỗi hay gặp."""
    r = rng.random()
    pid = rng.choice(["P01", "P01", "P02", "P02", "P03", "P04", "p01", "P1", "P010", "X"])
    qty = rng.choice(["1", "1", "2", "3", "5", "6", "10", "11", "20", "21", "0", "-1", "1x", "x", "", "999999999",
                      "1000000000", "01", "007", "+1", "1.5"])
    if r < 0.2:
        return "LOGIN " + rng.choice(USERS + ["user00", "user33", "user1", "User01", "user001", "admin", "user0a", ""])
    if r < 0.6:
        return f"ORDER {pid} {qty}".rstrip(" ") if qty else f"ORDER {pid}"
    if r < 0.72:
        return "LIST"
    if r < 0.78:
        return "QUIT"
    return rng.choice(["", " ", "HELLO", "login user01", "list", "LIST x", "ORDER", "ORDER P01", "ORDER P01 1 2",
                       "LOGIN", "LOGIN user01 user02", "QUIT now", "ORDER P01 1\t", "\tLIST", "LIST\t", "order P01 1"])
