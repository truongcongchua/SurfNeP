#!/usr/bin/env python3
"""Mở nhiều client echo cùng lúc để thử server dùng select hoặc đa luồng.

Dùng:  python3 tools/multi_echo.py <cổng> [số-client=50] [kiểu=hold]

  hold     mở N kết nối GIỮ NGUYÊN rồi mỗi kết nối gửi một dòng riêng và kiểm tra nhận đúng dòng của mình
  burst    mở N kết nối LIÊN TIẾP không đợi gì, rồi mới đọc/ghi (hàng đợi listen, fd truyền cho luồng)
  churn    N lượt kết nối - gửi - ngắt liên tiếp, rồi kiểm tra server vẫn phục vụ được

Mong đợi: tất cả đều "đúng". Dòng nào sai sẽ được in ra kèm số thứ tự kết nối.
"""
import socket
import sys

port = int(sys.argv[1])
n = int(sys.argv[2]) if len(sys.argv) > 2 else 50
mode = sys.argv[3] if len(sys.argv) > 3 else "hold"


def conn():
    s = socket.create_connection(("127.0.0.1", port), timeout=3)
    s.settimeout(3)
    return s


def echo(s, data):
    s.sendall(data)
    got = b""
    while len(got) < len(data):
        part = s.recv(len(data) - len(got))
        if not part:
            break
        got += part
    return got


bad = 0
if mode in ("hold", "burst"):
    socks = []
    for i in range(n):
        try:
            socks.append(conn())
        except OSError as e:
            print(f"kết nối {i}: không vào được ({e})")
            bad += 1
            socks.append(None)
    for i, s in enumerate(socks):
        if s is None:
            continue
        msg = f"client {i} gui dong rieng\n".encode()
        try:
            got = echo(s, msg)
        except OSError as e:
            got = f"lỗi {e}".encode()
        if got != msg:
            bad += 1
            print(f"kết nối {i}: gửi {msg!r}, nhận {got!r}")
    for s in socks:
        if s:
            s.close()
elif mode == "churn":
    for i in range(n):
        try:
            s = conn()
            got = echo(s, b"x\n")
            s.close()
            if got != b"x\n":
                bad += 1
                print(f"lượt {i}: nhận {got!r}")
                break
        except OSError as e:
            print(f"lượt {i}: lỗi {e}")
            bad += 1
            break
else:
    print(__doc__)
    sys.exit(1)
print("tất cả đúng" if not bad else f"{bad} kết nối sai")
