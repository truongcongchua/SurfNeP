#!/usr/bin/env python3
"""Tái hiện nhanh các lỗi của server đặt hàng (cần python3).

Dùng:  python3 tools/order_check.py <cổng> <chế-độ>

  race     32 client cùng LOGIN rồi ORDER P03 1 (kho P03 chỉ có 5): đúng ra đúng 5 người nhận 200, 27 người nhận 409
  burst    mở 20 kết nối LIÊN TIẾP không đợi, rồi mỗi kết nối tự LOGIN: mỗi kết nối phải nhận lời chào và phản hồi của riêng nó
  full     mở 33 kết nối giữ nguyên: kết nối thứ 33 phải nhận 503 SERVER_BUSY rồi bị đóng
  order    thử thứ tự kiểm tra và số lượng lạ: ORDER P01 abc / -1 / 1x / 0 khi chưa đăng nhập, rồi khi đã đăng nhập
  lines    32 client cùng gửi 200 lệnh ORDER/LIST: mọi phản hồi phải đúng định dạng (bắt lỗi dùng chung biến tách chuỗi)
"""
import socket
import sys
import threading
import time

port = int(sys.argv[1])
mode = sys.argv[2] if len(sys.argv) > 2 else "race"


def conn():
    s = socket.create_connection(("127.0.0.1", port), timeout=3)
    s.settimeout(3)
    return s


def readline(s, buf):
    while b"\n" not in buf[0]:
        d = s.recv(4096)
        if not d:
            return None
        buf[0] += d
    line, buf[0] = buf[0].split(b"\n", 1)
    return line.decode(errors="replace")


def ask(s, buf, cmd):
    s.sendall(cmd.encode() + b"\n")
    return readline(s, buf)


if mode == "race":
    results = []

    def worker(i):
        try:
            s = conn(); b = [b""]
            readline(s, b)
            ask(s, b, f"LOGIN user{i + 1:02d}")
            results.append(ask(s, b, "ORDER P03 1"))
            ask(s, b, "QUIT")
        except OSError as e:
            results.append(f"lỗi kết nối {i}: {type(e).__name__}")
    ts = [threading.Thread(target=worker, args=(i,)) for i in range(32)]
    [t.start() for t in ts]; [t.join() for t in ts]
    ok = sum(1 for r in results if r and r.startswith("200"))
    print(f"thành công: {ok} (đúng là 5); 409: {sum(1 for r in results if r and r.startswith('409'))}; khác: {[r for r in results if r and r[:3] not in ('200', '409')]}")
elif mode == "burst":
    socks = [conn() for _ in range(20)]
    bad = 0
    for i, s in enumerate(socks):
        b = [b""]
        try:
            greet = readline(s, b)
            reply = ask(s, b, f"LOGIN user{i + 1:02d}")
        except OSError as e:
            greet, reply = None, f"lỗi {type(e).__name__} (hết thời gian chờ?)"
        if greet != "200 OK" or reply != "200 OK":
            bad += 1
            print(f"kết nối {i}: lời chào {greet!r}, LOGIN -> {reply!r}")
    print("tất cả đúng" if not bad else f"{bad}/20 kết nối sai")
elif mode == "full":
    socks, outs = [], []
    for i in range(33):
        s = conn(); b = [b""]
        outs.append(readline(s, b)); socks.append((s, b))
    print("32 kết nối đầu:", set(outs[:32]), "| kết nối thứ 33:", outs[32])
    s, b = socks[32]
    time.sleep(0.3)
    try:
        s.settimeout(1)
        d = s.recv(10)
        print("sau 503 server", "đã đóng kết nối ✓" if d == b"" else f"CHƯA đóng, còn gửi {d!r}")
    except socket.timeout:
        print("sau 503 server CHƯA đóng kết nối (hết thời gian chờ)")
elif mode == "order":
    s = conn(); b = [b""]; readline(s, b)
    for cmd in ["ORDER P01 abc", "ORDER P99 0", "ORDER P01 -1", "ORDER P01 1x", "ORDER P01 0", "ORDER P01 1"]:
        print(f"chưa đăng nhập  {cmd:16} ->", ask(s, b, cmd))
    ask(s, b, "LOGIN user01")
    for cmd in ["ORDER P01 abc", "ORDER P99 1", "ORDER P99 0", "ORDER P01 -1", "ORDER P01 1x", "ORDER P01 +1", "ORDER P01 000000002", "ORDER P01 999"]:
        print(f"đã đăng nhập    {cmd:20} ->", ask(s, b, cmd))
elif mode == "lines":
    bad = []

    def worker(i):
        s = conn(); b = [b""]
        readline(s, b); ask(s, b, f"LOGIN user{i + 1:02d}")
        for k in range(200):
            r = ask(s, b, "ORDER P99 1" if k % 2 else "ORDER P02 1")
            if r not in ("404 PRODUCT_NOT_FOUND", "200 OK 200000", "409 INSUFFICIENT_STOCK"):
                bad.append(r)
    ts = [threading.Thread(target=worker, args=(i,)) for i in range(32)]
    [t.start() for t in ts]; [t.join() for t in ts]
    print("phản hồi lạ:", len(bad), set(bad) if bad else "")
else:
    print(__doc__)
