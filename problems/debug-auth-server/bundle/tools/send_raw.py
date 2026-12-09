#!/usr/bin/env python3
"""Gửi dữ liệu thô tới server theo từng mảnh, để tái hiện lỗi ghép dòng.

Dùng:  python3 tools/send_raw.py <cổng> <mảnh> [mảnh ...] [--rst]

Mỗi <mảnh> là một chuỗi, hiểu các dấu thoát \\n \\r \\t \\xNN \\\\ ; hoặc `wait=0.3` (nghỉ 0.3 giây).
Gửi xong chờ 0.6 giây rồi in những gì server trả lời (repr) và đóng kết nối (đóng thường; dùng --rst để đóng bằng RST).

Ví dụ:
    python3 tools/send_raw.py 9000 'LIST\\n'                      # bình thường
    python3 tools/send_raw.py 9000 'LI' wait=0.3 'ST\\n'          # lệnh bị cắt đôi, nửa sau đến muộn
    python3 tools/send_raw.py 9000 'LIS'                          # gửi dở rồi đóng (dòng chưa có \\n)
    python3 tools/send_raw.py 9000 'GET  P01\\n'                  # hai dấu cách: đề bảo 400
    python3 tools/send_raw.py 9000 'LIST\\r' wait=0.2 '\\n'       # \\r và \\n ở hai lần gửi
    python3 tools/send_raw.py 9000 'a' 'b' 'c' '\\n' --rst        # từng ký tự, kết thúc bằng RST
"""
import socket
import struct
import sys
import time


def unescape(s):
    return s.encode("latin-1", "backslashreplace").decode("unicode_escape").encode("latin-1")


args = [a for a in sys.argv[1:] if a != "--rst"]
rst = "--rst" in sys.argv
if len(args) < 2:
    print(__doc__)
    sys.exit(1)

port = int(args[0])
s = socket.create_connection(("127.0.0.1", port), timeout=2)
s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)   # mỗi mảnh là một lần send riêng, không bị gộp
for piece in args[1:]:
    if piece.startswith("wait="):
        time.sleep(float(piece[5:]))
    else:
        data = unescape(piece)
        print("gửi  ", data)
        s.sendall(data)
        time.sleep(0.02)

time.sleep(0.6)
s.settimeout(0.3)
got = b""
try:
    while True:
        part = s.recv(65536)
        if not part:
            print("(server đã đóng kết nối)")
            break
        got += part
except socket.timeout:
    pass
except ConnectionResetError:
    print("(bị reset)")
print("nhận ", got)
if rst:
    s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
s.close()
