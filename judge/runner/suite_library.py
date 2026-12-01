"""Mô hình chuẩn của đề thi thử 6: Mượn/trả sách qua TCP (mock-library-tcp / mock-library-client)."""

BOOKS = [("B01", "Lap_trinh_mang", 2), ("B02", "Mang_may_tinh", 1), ("B03", "He_dieu_hanh", 3),
         ("B04", "Co_so_du_lieu", 1), ("B05", "Lap_trinh_C", 2), ("B06", "Cau_truc_du_lieu", 1)]
READERS = [f"sv{i:02d}" for i in range(1, 33)]
LIMIT = 3


def valid_reader(s):
    return len(s) == 4 and s[:2] == "sv" and all(c in "0123456789" for c in s[2:]) and 1 <= int(s[2:]) <= 32


class Model:
    """Số bản còn lại theo sách + danh sách đang mượn theo bạn đọc (dùng chung mọi kết nối)."""

    def __init__(self):
        self.title = {b: t for b, t, _ in BOOKS}
        self.left = {b: n for b, _, n in BOOKS}
        self.loans = {}  # bạn đọc -> [mã sách theo thứ tự mượn]

    def run(self, conn, line):
        if line.endswith("\r"):
            line = line[:-1]
        w = [t for t in line.split(" ") if t]
        n, cmd = len(w), (w[0] if w else "")
        me = conn.get("user")
        if cmd == "LOGIN" and n == 2:
            if valid_reader(w[1]):
                conn["user"] = w[1]
                return ["200 OK"], False
            return ["403 INVALID_ACCOUNT"], False
        if cmd == "SEARCH" and n == 2:
            kw = w[1].lower()
            hits = [f"{b}|{t}|{self.left[b]}" for b, t, _ in BOOKS if kw in t.lower()]
            return (["200 OK"] + hits + ["END"] if hits else ["404 NOT_FOUND"]), False
        if cmd in ("BORROW", "RETURN") and n == 2:
            if not me:
                return ["401 NOT_LOGGED_IN"], False
            b = w[1]
            if b not in self.left:
                return ["404 BOOK_NOT_FOUND"], False
            mine = self.loans.setdefault(me, [])
            if cmd == "BORROW":
                if b in mine:
                    return ["409 ALREADY_BORROWED"], False
                if len(mine) >= LIMIT:
                    return ["403 LIMIT_EXCEEDED"], False
                if self.left[b] == 0:
                    return ["409 NOT_AVAILABLE"], False
                self.left[b] -= 1
                mine.append(b)
                return ["200 OK"], False
            if b not in mine:
                return ["409 NOT_BORROWED"], False
            mine.remove(b)
            self.left[b] += 1
            return ["200 OK"], False
        if cmd == "MYBOOKS" and n == 1:
            if not me:
                return ["401 NOT_LOGGED_IN"], False
            return ["200 OK"] + [f"{b}|{self.title[b]}" for b in self.loans.get(me, [])] + ["END"], False
        if cmd == "QUIT" and n == 1:
            return ["200 OK"], True
        return ["400 BAD_REQUEST"], False


def random_line(rng):
    r = rng.random()
    b = rng.choice(["B01", "B02", "B03", "B04", "B05", "B06", "B07", "b01", "B1", "B010"])
    if r < 0.15:
        return "LOGIN " + rng.choice(READERS[:6] + ["sv00", "sv33", "SV01", "sv1", "sv001"])
    if r < 0.45:
        return f"BORROW {b}"
    if r < 0.65:
        return f"RETURN {b}"
    if r < 0.75:
        return "MYBOOKS"
    if r < 0.85:
        return "SEARCH " + rng.choice(["lap", "LAP", "Mang", "du_lieu", "_", "trinh_C", "xyz", "c", "Lap_trinh_mang", "h"])
    if r < 0.88:
        return "QUIT"
    return rng.choice(["", "HELLO", "SEARCH", "SEARCH a b", "BORROW", "BORROW B01 B02", "RETURN", "MYBOOKS x",
                       "mybooks", "borrow B01", "LOGIN", "LOGIN sv01 x", "QUIT now"])
