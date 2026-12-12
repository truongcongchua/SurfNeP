"""Sinh problems/proj-search/files/flights.txt (và bản dùng chung cho proj-seat-hold, proj-notify, proj-mini-server).
Mọi giờ tính từ NOW = 1797355800 (2026-12-16 00:30 giờ Việt Nam) để kết quả của SEARCH không phụ thuộc ngày chạy.

    python judge/proj/make_flights.py
"""
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
NOW = 1797355800   # 17:30 UTC = 00:30 ngày hôm sau giờ Việt Nam: ngày UTC khác ngày Việt Nam
DAY0 = (NOW + 25200) // 86400   # hôm nay theo giờ Việt Nam


def at(day, hh, mm=0, ss=0):
    """Giờ Unix của hh:mm:ss (giờ Việt Nam) ở ngày DAY0 + day."""
    return (DAY0 + day) * 86400 + hh * 3600 + mm * 60 + ss - 25200


def seats(business, k):
    return "%d%s" % ((k - 1) // 4 + 1, "ACDF"[(k - 1) % 4]) if business else "%d%s" % ((k - 1) // 6 + 10, "ABCDEF"[(k - 1) % 6])


def generate():
    rng = random.Random(7)
    rows = []
    fid = 1
    routes = [("HAN", "SGN", 130), ("SGN", "HAN", 130), ("HAN", "DAD", 80), ("DAD", "HAN", 80), ("SGN", "DAD", 80), ("DAD", "SGN", 80)]
    airlines = {"VN": 1.0, "VJ": 0.6, "VU": 0.7}
    base = {130: 2800000, 80: 1900000}
    num = 100
    for (a, b, minutes) in routes:
        for code, factor in airlines.items():
            if code == "VU" and (a, b) in (("SGN", "DAD"), ("DAD", "SGN")) and fid % 2:
                continue
            for day in range(0, 4):
                for hh in (6 + rng.randrange(3), 11 + rng.randrange(3), 17 + rng.randrange(3)):
                    mm = rng.choice([0, 15, 30, 45])
                    econ_total = rng.choice([24, 30, 36])
                    taken_econ = rng.sample([seats(False, k) for k in range(1, econ_total + 1)], rng.randrange(0, econ_total // 2))
                    bus_total = rng.choice([8, 12])
                    taken_bus = rng.sample([seats(True, k) for k in range(1, bus_total + 1)], rng.randrange(0, 4))
                    price = int(base[minutes] * factor * rng.uniform(0.85, 1.2) / 10000) * 10000
                    rows.append((fid, code, "%s%d" % (code, num), a, b, at(day, hh, mm), minutes + rng.choice([-5, 0, 0, 5, 10]), "SCHEDULED",
                                 econ_total, price, bus_total, int(price * 2.4 / 10000) * 10000, ",".join(taken_econ + taken_bus) or "-"))
                    fid += 1
                    num += 1
    # chuyến cho các ca biên (id >= 900)
    full_econ = ",".join(seats(False, k) for k in range(1, 7))
    edge = [
        (901, "VN", "VN901", "HAN", "SGN", NOW + 10800, 130, "SCHEDULED", 12, 1500000, 4, 3600000, "-"),          # đúng 3 giờ nữa: còn bán
        (902, "VN", "VN902", "HAN", "SGN", NOW + 10799, 130, "SCHEDULED", 12, 1400000, 4, 3400000, "-"),          # thiếu 1 giây: không bán
        (903, "VJ", "VJ903", "HAN", "SGN", at(1, 9), 130, "CANCELLED", 12, 900000, 4, 2100000, "-"),
        (904, "VJ", "VJ904", "HAN", "SGN", at(1, 10), 135, "DELAYED", 12, 950000, 4, 2200000, "-"),
        (905, "VU", "VU905", "HAN", "SGN", at(1, 11), 130, "RESCHEDULED", 12, 980000, 4, 2300000, "-"),
        (906, "VN", "VN906", "HAN", "SGN", at(1, 12), 130, "SCHEDULED", 6, 1000000, 4, 2400000, full_econ),         # hết ghế phổ thông
        (907, "VN", "VN907", "HAN", "SGN", at(1, 13), 130, "SCHEDULED", 6, 1010000, 4, 2410000, "10A,10B,10C,10D"),  # còn 2 ghế
        (908, "VJ", "VJ908", "HAN", "SGN", at(1, 14), 130, "SCHEDULED", 0, 0, 4, 2500000, "-"),                   # chỉ có hạng thương gia
        (909, "VN", "VN909", "SGN", "HAN", at(2, 8), 130, "SCHEDULED", 240, 1100000, 4, 2600000, "10A,10B"),       # 240 ghế: SEATMAP bị cắt ở 200 dòng
        (910, "VJ", "VJ910", "HAN", "DAD", at(1, 23, 59, 59), 80, "SCHEDULED", 12, 800000, 4, 1900000, "-"),      # 23:59:59 giờ VN ngày 1
        (911, "VJ", "VJ911", "HAN", "DAD", at(2, 0, 0, 0), 80, "SCHEDULED", 12, 810000, 4, 1910000, "-"),         # 00:00:00 giờ VN ngày 2
        (912, "VN", "VN912", "HAN", "SGN", NOW - 100, 130, "SCHEDULED", 12, 700000, 4, 1700000, "-"),             # đã bay
        (913, "VU", "VU913", "HAN", "SGN", at(2, 15), 130, "SCHEDULED", 12, 1200000, 4, 2900000, "-"),            # 913 và 914: cùng giờ, cùng giá
        (914, "VJ", "VJ914", "HAN", "SGN", at(2, 15), 130, "SCHEDULED", 12, 1200000, 4, 2900000, "-"),
        (915, "VU", "VU915", "HAN", "SGN", at(2, 16), 130, "SCHEDULED", 12, 1250000, 4, 2900000, "-"),            # cùng thời gian bay với 916
        (916, "VJ", "VJ916", "HAN", "SGN", at(2, 14), 130, "SCHEDULED", 12, 1300000, 4, 2950000, "-"),
        (917, "VN", "VN917", "HAN", "SGN", at(3, 6), 120, "SCHEDULED", 12, 3100000, 4, 7000000, "-"),             # bay ngắn nhất, đắt nhất
        (918, "VN", "VN918", "SGN", "HAN", at(3, 20), 130, "SCHEDULED", 12, 1800000, 4, 4200000, "-"),            # chiều về
        (919, "VJ", "VJ919", "SGN", "HAN", at(3, 7), 130, "SCHEDULED", 12, 1000000, 4, 2400000, "-"),
    ]
    many = [(1000 + k, "VJ", "VJ%d" % (2000 + k), "XAA", "XBB", at(3, 10) + k * 60, 90, "SCHEDULED", 12, 800000 + 10000 * (k % 17), 4, 1900000, "-")
            for k in range(205)]
    return rows + edge + many


def main():
    rows = generate()
    text = "# id hãng số-hiệu từ đến giờ-đi(unix) số-phút trạng-thái ghế-pt giá-pt ghế-tg giá-tg ghế-đã-có-người\n"
    text += "".join(" ".join(str(x) for x in r) + "\n" for r in rows)
    for pid in ("proj-search", "proj-seat-hold", "proj-notify", "proj-http-listener", "proj-mini-server"):
        d = os.path.join(ROOT, "problems", pid, "files")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "flights.txt"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    print("NOW =", NOW, "DAY0 =", DAY0, "| chuyến:", len(rows))


if __name__ == "__main__":
    main()
