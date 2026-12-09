#!/usr/bin/env python3
"""Server echo THEO DÒNG nhưng gửi lại từng byte một (có độ trễ): để tái hiện lỗi client coi một recv là một dòng.

Dùng:  python3 tools/slow_echo.py 9000 [độ-trễ-giữa-các-byte-giây=0.02]
Server nhận từng dòng (kết thúc bằng \\n); in ra những byte nhận được (để xem client gửi gì),
rồi echo lại đúng dòng đó, mỗi byte một lần send.
"""
import socket
import sys
import time

port = int(sys.argv[1])
delay = float(sys.argv[2]) if len(sys.argv) > 2 else 0.02

srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("0.0.0.0", port))
srv.listen(5)
print(f"slow_echo nghe ở cổng {port}, trễ {delay}s giữa các byte")
while True:
    conn, addr = srv.accept()
    print("client", addr)
    buf = b""
    while True:
        data = conn.recv(4096)
        if not data:
            break
        print("nhận", data)
        buf += data
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            for b in line + b"\n":
                conn.send(bytes([b]))
                time.sleep(delay)
    if buf:
        print("dòng dở (không có \\n), bỏ qua:", buf)
    conn.close()
