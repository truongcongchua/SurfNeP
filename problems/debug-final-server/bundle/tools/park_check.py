#!/usr/bin/env python3
"""Tái hiện các lỗi của server bãi đỗ xe (cần python3).

Dùng:  python3 tools/park_check.py <cổng> <chế-độ>
(Khởi động lại server trước mỗi chế độ: các chế độ dùng chung tài khoản user01.. và vị trí 5, 7 nên để lại dấu vết cho nhau.)

  parkrace   32 client (mỗi người một tài khoản) cùng PARK 7: đúng ra đúng 1 người nhận 200, 31 người nhận SLOT_OCCUPIED
  loginrace  32 kết nối cùng LOGIN user01: đúng ra đúng 1 kết nối nhận 200, 31 nhận ACCOUNT_IN_USE
  release    A đăng nhập + PARK 5 rồi MẤT KẾT NỐI (đóng đột ngột); B đăng nhập lại user01 và PARK 5: phải thành công
  order      thứ tự lỗi của PARK và độ dài số vị trí (0005, 0000, 21, 5x ...)
  split      một lệnh bị cắt đôi ('LIS' rồi 'T'): phần dở phải được giữ lại
"""
import socket
import struct
import sys
import threading
import time

port = int(sys.argv[1])
mode = sys.argv[2] if len(sys.argv) > 2 else "parkrace"


def conn():
    s = socket.create_connection(("127.0.0.1", port), timeout=3)
    s.settimeout(3)
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    return s


def ask(s, cmd, buf):
    s.sendall(cmd.encode() + b"\n")
    while b"\n" not in buf[0]:
        d = s.recv(4096)
        if not d:
            return None
        buf[0] += d
    line, buf[0] = buf[0].split(b"\n", 1)
    return line.decode(errors="replace")


def rst_close(s):
    s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
    s.close()


if mode in ("parkrace", "loginrace"):
    out = []
    keep = []   # giữ mọi kết nối mở tới khi xong: kết nối đóng sẽ trả lại vị trí/tài khoản và làm sai kết quả

    def worker(i):
        s = conn(); b = [b""]
        keep.append(s)
        if mode == "parkrace":
            ask(s, f"LOGIN user{i + 1:02d} 123456", b)
            out.append(ask(s, "PARK 7", b))
        else:
            out.append(ask(s, "LOGIN user01 123456", b))
    ts = [threading.Thread(target=worker, args=(i,)) for i in range(32)]
    [t.start() for t in ts]; [t.join() for t in ts]
    ok = [r for r in out if r and r.startswith("200")]
    print(f"thành công: {len(ok)} (đúng là 1); còn lại:", sorted(set(r for r in out if r and not r.startswith('200'))))
elif mode == "release":
    a = conn(); b = [b""]
    print("A LOGIN:", ask(a, "LOGIN user01 123456", b), "| A PARK 5:", ask(a, "PARK 5", b))
    rst_close(a)
    time.sleep(0.3)
    c = conn(); d = [b""]
    print("B LOGIN user01:", ask(c, "LOGIN user01 123456", d), "(đúng ra: 200 OK)")
    print("B PARK 5:", ask(c, "PARK 5", d), "(đúng ra: 200 OK 5)")
elif mode == "order":
    s = conn(); b = [b""]
    print("chưa đăng nhập PARK abc ->", ask(s, "PARK abc", b), "(đúng ra: 400)")
    print("chưa đăng nhập PARK 5   ->", ask(s, "PARK 5", b), "(đúng ra: 401 NOT_LOGGED_IN)")
    ask(s, "LOGIN user02 123456", b)
    for slot in ["5", "05", "005", "0005", "0000", "0", "21", "5x", "+5", "20"]:
        print(f"PARK {slot:5} ->", ask(s, "PARK " + slot, b))
        ask(s, "LEAVE 5", b); ask(s, "LEAVE 20", b)
    c = conn(); d = [b""]
    ask(c, "LOGIN user03 123456", d); ask(c, "PARK 9", d)
    print("user02 PARK 9 khi user03 đang giữ 9 ->", ask(s, "PARK 9", b), "(đúng ra: 409 SLOT_OCCUPIED)")
    ask(s, "PARK 12", b)
    print("user02 PARK 9 khi đã giữ 12 và 9 có người ->", ask(s, "PARK 9", b), "(đúng ra: 409 ALREADY_PARKED)")
elif mode == "split":
    s = conn(); b = [b""]
    ask(s, "LOGIN user01 123456", b)
    s.sendall(b"LIS")
    time.sleep(0.3)
    s.sendall(b"T\n")
    print("LIS + T ->", s.recv(4096)[:80], "(đúng ra: 200 OK 1:FREE,2:FREE,...)")
else:
    print(__doc__)
