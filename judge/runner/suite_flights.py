"""Mô hình Python (oracle độc lập) của SEARCH / COMPARE / SEATMAP trên flights.txt, dùng cho proj-search, proj-seat-hold, proj-notify, proj-mini-server.

flights.txt: <id> <hãng> <số hiệu> <từ> <đến> <giờ đi unix> <số phút> <trạng thái> <ghế pt> <giá pt> <ghế tg> <giá tg> <ghế đã có người|->
Tên ghế: phổ thông 10A..10F, 11A.. (6 ghế mỗi hàng); thương gia 1A 1C 1D 1F, 2A.. (4 ghế mỗi hàng).
"""
import datetime
import re

NOW = 1797355800   # 17:30 UTC = 00:30 giờ Việt Nam hôm sau
NAMES = {"VN": "Vietnam Airlines", "VJ": "Vietjet Air", "VU": "Vietravel Airlines"}
MAX_ROWS = 200
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def seat_name(business, k):
    return "%d%s" % ((k - 1) // 4 + 1, "ACDF"[(k - 1) % 4]) if business else "%d%s" % ((k - 1) // 6 + 10, "ABCDEF"[(k - 1) % 6])


class Flight:
    def __init__(self, parts):
        (self.id, self.airline, self.number, self.frm, self.to, depart, minutes, self.status,
         econ_total, econ_price, bus_total, bus_price) = parts[:12]
        self.id = int(self.id)
        self.depart, self.minutes = int(depart), int(minutes)
        self.econ_total, self.econ_price, self.bus_total, self.bus_price = int(econ_total), int(econ_price), int(bus_total), int(bus_price)
        taken = parts[12] if len(parts) > 12 else "-"
        self.taken = set() if taken == "-" else set(taken.split(","))

    def total(self, business):
        return self.bus_total if business else self.econ_total

    def price(self, business):
        return self.bus_price if business else self.econ_price

    def seats(self, business):
        return [seat_name(business, k) for k in range(1, self.total(business) + 1)]

    def free(self, business, extra_taken=()):
        return sum(1 for s in self.seats(business) if s not in self.taken and s not in extra_taken)


def load(text):
    out = []
    for line in text.split("\n"):
        if not line.strip() or line.startswith("#"):
            continue
        out.append(Flight(line.split()))
    return out


def vn_day(t):
    return (t + 25200) // 86400


def parse_date(s):
    if not DATE.fullmatch(s):
        return None
    try:
        d = datetime.date(int(s[:4]), int(s[5:7]), int(s[8:10]))
    except ValueError:
        return None
    if d.year < 1970:
        return None
    return d.toordinal() - datetime.date(1970, 1, 1).toordinal()


def is_airport(s):
    return len(s) == 3 and s.isascii() and s.isupper() and s.isalpha()


def valid_search(frm, to, date, ret, n, cls, sort, airline, now=NOW):
    d = parse_date(date)
    if not (is_airport(frm) and is_airport(to) and frm != to and d is not None and d >= vn_day(now)):
        return False
    if ret != "":
        r = parse_date(ret)
        if r is None or r < d:
            return False
    return (len(n) == 1 and n in "123456789" and cls in ("ECONOMY", "BUSINESS") and sort in ("", "PRICE", "DURATION", "DEPART")
            and (airline == "" or (len(airline) == 2 and airline.isascii() and airline.isupper() and airline.isalpha())))


class Catalog:
    def __init__(self, text, now=NOW):
        self.flights = load(text)
        self.now = now
        self.by_id = {f.id: f for f in self.flights}

    def eligible(self, f, frm, to, day, n, business, airline="", taken_extra=None):
        if f.frm != frm or f.to != to or f.status not in ("SCHEDULED", "DELAYED"):
            return False
        if vn_day(f.depart) != day or f.depart < self.now + 3 * 3600:
            return False
        if airline and f.airline != airline:
            return False
        return f.free(business, (taken_extra or {}).get(f.id, ())) >= n

    def pick(self, frm, to, day, n, business, airline, sort, taken_extra=None):
        fl = [f for f in self.flights if self.eligible(f, frm, to, day, n, business, airline, taken_extra)]
        if sort == "DURATION":
            fl.sort(key=lambda f: (f.minutes, f.depart, f.id))
        elif sort == "DEPART":
            fl.sort(key=lambda f: (f.depart, f.id))
        else:
            fl.sort(key=lambda f: (f.price(business), f.depart, f.id))
        return fl

    def row(self, direction, f, business, taken_extra=None):
        return [direction, str(f.id), f.airline, NAMES[f.airline], f.number, f.frm, f.to, str(f.depart), str(f.depart + f.minutes * 60),
                str(f.minutes), "BUSINESS" if business else "ECONOMY", str(f.price(business)),
                str(f.free(business, (taken_extra or {}).get(f.id, ()))), f.status]

    def search(self, frm, to, date, ret, n, cls, sort, airline, taken_extra=None):
        """Trả danh sách ROW mong đợi, hoặc None nếu tham số không hợp lệ (200)."""
        if not valid_search(frm, to, date, ret, n, cls, sort, airline, self.now):
            return None
        business, n = cls == "BUSINESS", int(n)
        rows = [self.row("OUT", f, business, taken_extra) for f in self.pick(frm, to, parse_date(date), n, business, airline, sort, taken_extra)]
        if ret != "":
            rows += [self.row("RET", f, business, taken_extra) for f in self.pick(to, frm, parse_date(ret), n, business, airline, sort, taken_extra)]
        return rows[:MAX_ROWS]

    def compare(self, frm, to, date, n, cls):
        if not valid_search(frm, to, date, "", n, cls, "", "", self.now):
            return None
        business = cls == "BUSINESS"
        fl = self.pick(frm, to, parse_date(date), int(n), business, "", "PRICE")
        rows = []
        for code in sorted({f.airline for f in fl}):
            mine = [f for f in fl if f.airline == code]
            prices = [f.price(business) for f in mine]
            rows.append([code, NAMES[code], str(len(mine)), str(min(prices)), str(sum(prices) // len(prices)),
                         str(min(f.minutes for f in mine)), str(min(f.depart for f in mine))])
        return rows

    def seatmap(self, fid, cls, taken_extra=None):
        """Trả (mã, rows): 200 nếu sai khuôn, 210 nếu không có chuyến, 100 nếu có (rows)."""
        if not (fid.isascii() and fid.isdigit() and len(fid) <= 9) or cls not in ("ECONOMY", "BUSINESS"):
            return 200, None
        f = self.by_id.get(int(fid))
        if f is None:
            return 210, None
        extra = (taken_extra or {}).get(f.id, ())
        business = cls == "BUSINESS"
        return 100, [[s, "TAKEN" if s in f.taken or s in extra else "FREE"] for s in f.seats(business)][:MAX_ROWS]
