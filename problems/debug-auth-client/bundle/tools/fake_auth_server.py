#!/usr/bin/env python3
"""Server tài khoản giả (một client mỗi lần) để thử client chạy kịch bản.

Dùng:  python3 tools/fake_auth_server.py <cổng> [--full] [--chunk N] [--delay S]

  --full     lời chào là 500 FULL rồi đóng kết nối (client đúng in '* 500 FULL' và thoát, không gửi lệnh)
  --chunk N  mỗi lần send chỉ N byte (thử phản hồi đến từng mảnh)
  --delay S  nghỉ S giây giữa hai lần send (mặc định 0.01)

Hiểu: LOGIN <user> <pass> (chỉ chấp nhận an 1234), WHOAMI, LOGOUT, QUIT; mọi thứ khác 999 UNKNOWN ERROR.
In ra từng dòng client gửi, kèm repr để thấy '\\r' hay '\\n' thừa.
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
print(f"fake_auth_server nghe ở cổng {port}")
while True:
    c, addr = srv.accept()
    c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    print("client", addr)
    user = None
    try:
        if "--full" in args:
            send(c, "500 FULL\n")
            c.close()
            continue
        send(c, "100 OK WELCOME\n")
        buf = b""
        done = False
        while not done:
            d = c.recv(4096)
            if not d:
                break
            buf += d
            while b"\n" in buf and not done:
                raw, buf = buf.split(b"\n", 1)
                print("  client gửi:", repr(raw))
                cmd = raw.rstrip(b"\r").decode(errors="replace")
                w = cmd.split(" ")
                if cmd == "QUIT":
                    send(c, "100 OK\n")
                    done = True
                elif cmd == "WHOAMI":
                    send(c, f"100 OK {user}\n" if user else "204 LOGIN FIRST\n")
                elif cmd == "LOGOUT":
                    send(c, "100 OK\n" if user else "204 LOGIN FIRST\n")
                    user = None
                elif w[0] == "LOGIN" and len(w) == 3:
                    if (w[1], w[2]) == ("an", "1234"):
                        user = "an"
                        send(c, "100 OK an\n")
                    else:
                        send(c, "203 DENIED\n")
                else:
                    send(c, "999 UNKNOWN ERROR\n")
    except (BrokenPipeError, ConnectionResetError):
        print("  client đã đóng kết nối")
    c.close()
