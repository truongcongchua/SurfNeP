#!/usr/bin/env python3
"""Server bãi đỗ xe giả (một client mỗi lần), KHÔNG gửi lời chào, để thử client.

Dùng:  python3 tools/fake_park_server.py <cổng> [--chunk N] [--delay S] [--close-after K]

  --chunk N        mỗi lần send chỉ N byte
  --delay S        nghỉ S giây giữa hai lần send (mặc định 0.01)
  --close-after K  đóng kết nối ngay sau khi nhận lệnh thứ K (không trả lời): client đúng phải thoát mã 0

Hiểu: LOGIN user01 123456, LIST, PARK n, LEAVE n, MY_SLOT, QUIT; mọi thứ khác 400 BAD_REQUEST.
In ra từng dòng client gửi (repr). Server KHÔNG nói trước: nếu client đứng chờ lời chào thì đó là lỗi của client.
"""
import socket
import sys
import time

args = sys.argv[1:]
if not args:
    print(__doc__)
    sys.exit(1)
port = int(args[0])


def opt(name, default):
    return args[args.index(name) + 1] if name in args else default


chunk = int(opt("--chunk", 0))
delay = float(opt("--delay", 0.01))
close_after = int(opt("--close-after", 0))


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
print(f"fake_park_server nghe ở cổng {port}")
slots = {}
while True:
    c, addr = srv.accept()
    c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    print("client", addr)
    logged, mine, count = False, None, 0
    buf = b""
    try:
        done = False
        while not done:
            d = c.recv(4096)
            if not d:
                break
            buf += d
            while b"\n" in buf and not done:
                raw, buf = buf.split(b"\n", 1)
                count += 1
                print("  client gửi:", repr(raw))
                if close_after and count >= close_after:
                    done = True
                    break
                w = raw.rstrip(b"\r").decode(errors="replace").split(" ")
                if w == ["QUIT"]:
                    send(c, "200 OK\n")
                    done = True
                elif w[0] == "LOGIN" and len(w) == 3:
                    logged = (w[1], w[2]) == ("user01", "123456")
                    send(c, "200 OK\n" if logged else "401 UNAUTHORIZED BAD_CREDENTIALS\n")
                elif not logged and w[0] in ("LIST", "PARK", "LEAVE", "MY_SLOT"):
                    send(c, "401 UNAUTHORIZED NOT_LOGGED_IN\n")
                elif w == ["LIST"]:
                    send(c, "200 OK " + ",".join(f"{i}:{'OCCUPIED' if i == mine else 'FREE'}" for i in range(1, 21)) + "\n")
                elif w[0] == "PARK" and len(w) == 2 and w[1].isdigit() and 1 <= int(w[1]) <= 20:
                    mine = int(w[1])
                    send(c, f"200 OK {mine}\n")
                elif w[0] == "LEAVE" and len(w) == 2 and w[1].isdigit() and int(w[1]) == mine:
                    send(c, f"200 OK {mine}\n")
                    mine = None
                elif w == ["MY_SLOT"]:
                    send(c, f"200 OK {mine}\n" if mine else "200 OK NONE\n")
                else:
                    send(c, "400 BAD_REQUEST\n")
    except (BrokenPipeError, ConnectionResetError):
        print("  client đã đóng kết nối")
    c.close()
