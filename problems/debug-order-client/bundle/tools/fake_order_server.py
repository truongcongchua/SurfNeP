#!/usr/bin/env python3
"""Server đặt hàng giả (một client mỗi lần) để thử client, có thể gửi phản hồi theo từng mảnh nhỏ.

Dùng:  python3 tools/fake_order_server.py <cổng> [--chunk N] [--delay S] [--busy] [--long] [--percent]

  --chunk N   mỗi lần send chỉ N byte (mặc định gửi nguyên phản hồi một lần)
  --delay S   nghỉ S giây giữa hai lần send (mặc định 0.01)
  --busy      lời chào là 503 SERVER_BUSY rồi đóng kết nối (client đúng phải thoát mã 0, không chờ bàn phím)
  --long      LOGIN trả về một dòng dài ~1000 byte
  --percent   ORDER trả về dòng có ký tự % (client không được hiểu nó là định dạng printf)

Hiểu: LOGIN <tên>, LIST, ORDER <mã> <n>, QUIT; mọi thứ khác trả 400 BAD_REQUEST. In ra những dòng client gửi.
"""
import socket
import sys
import time

args = sys.argv[1:]
if not args:
    print(__doc__)
    sys.exit(1)
port = int(args[0])


def opt(name, default=None):
    return args[args.index(name) + 1] if name in args else default


chunk = int(opt("--chunk", 0))
delay = float(opt("--delay", 0.01))
stock = {"P01": 10, "P02": 20, "P03": 5}
price = {"P01": 100000, "P02": 200000, "P03": 2000000}
name = {"P01": "Mouse", "P02": "Keyboard", "P03": "Monitor"}


def send(c, text):
    data = text.encode()
    if chunk <= 0:
        c.sendall(data)
        return
    for i in range(0, len(data), chunk):
        c.sendall(data[i:i + chunk])
        time.sleep(delay)


srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("0.0.0.0", port))
srv.listen(5)
print(f"fake_order_server nghe ở cổng {port}")
while True:
    c, addr = srv.accept()
    c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    print("client", addr)
    try:
        if "--busy" in args:
            send(c, "503 SERVER_BUSY\n")
            c.close()
            continue
        send(c, "200 OK\n")
        buf = b""
        done = False
        while not done:
            d = c.recv(4096)
            if not d:
                break
            buf += d
            while b"\n" in buf and not done:
                line, buf = buf.split(b"\n", 1)
                cmd = line.decode(errors="replace")
                print("  client gửi:", repr(cmd))
                p = cmd.split(" ")
                if p[0] == "LOGIN" and len(p) == 2:
                    send(c, ("200 OK " + "x" * 992 if "--long" in args else "200 OK") + "\n")
                elif cmd == "LIST":
                    send(c, "200 OK\n" + "".join(f"{k}|{name[k]}|{price[k]}|{stock[k]}\n" for k in stock) + "END\n")
                elif p[0] == "ORDER" and len(p) == 3 and p[1] in stock and p[2].isdigit() and 1 <= int(p[2]) <= stock[p[1]]:
                    stock[p[1]] -= int(p[2])
                    if "--percent" in args:
                        send(c, "200 OK 100% xong %s %d\n")
                    else:
                        send(c, "200 OK %d\n" % (int(p[2]) * price[p[1]]))
                elif cmd == "QUIT":
                    send(c, "200 OK\n")
                    done = True
                else:
                    send(c, "400 BAD_REQUEST\n")
    except (BrokenPipeError, ConnectionResetError):
        print("  client đã đóng kết nối")
    c.close()
