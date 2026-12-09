#!/usr/bin/env python3
"""Server giả cho bài client "LIST tới END": trả khối phản hồi theo từng mảnh nhỏ để tái hiện lỗi ghép dòng.

Dùng:  python3 tools/slow_server.py <cổng> [kích-thước-mảnh=1] [độ-trễ-giây=0.02] [--long] [--ending]

  --long    thêm một dòng dữ liệu dài 1000 byte
  --ending  thêm dòng dữ liệu bắt đầu bằng chữ END (ENDING|Mouse|1|1)

Khi client gửi LIST\\n, server trả:  200 OK, các dòng sản phẩm, END; mỗi lần send chỉ <kích-thước-mảnh> byte.
Server in ra những byte nhận được từ client để bạn xem client gửi gì. Ctrl+C để dừng.
"""
import socket
import sys
import time

args = [a for a in sys.argv[1:] if not a.startswith("--")]
flags = {a for a in sys.argv[1:] if a.startswith("--")}
if not args:
    print(__doc__)
    sys.exit(1)
port = int(args[0])
chunk = int(args[1]) if len(args) > 1 else 1
delay = float(args[2]) if len(args) > 2 else 0.02

lines = ["200 OK", "P01|Mouse|100000|10", "P02|Keyboard|200000|20"]
if "--ending" in flags:
    lines.append("ENDING|Mouse|1|1")
if "--long" in flags:
    lines.append("P99|" + "x" * 996)
lines += ["P03|Monitor|2000000|5", "END"]
payload = "".join(x + "\n" for x in lines).encode()

srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("0.0.0.0", port))
srv.listen(5)
srv.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
print(f"slow_server nghe ở cổng {port}: mảnh {chunk} byte, trễ {delay}s, {len(lines)} dòng")
while True:
    conn, addr = srv.accept()
    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    print("client", addr)
    try:
        req = conn.recv(4096)
        print("client gửi:", req)
        for i in range(0, len(payload), chunk):
            conn.send(payload[i:i + chunk])
            time.sleep(delay)
        time.sleep(0.5)   # giữ kết nối mở một lúc: client đúng sẽ tự thoát ngay sau END
        print("đã gửi xong", len(payload), "byte")
    except (BrokenPipeError, ConnectionResetError):
        print("client đã đóng kết nối trước khi server gửi xong (client thoát sớm?)")
    conn.close()
