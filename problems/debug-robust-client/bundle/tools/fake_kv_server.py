#!/usr/bin/env python3
"""Kho PUT/GET giả (một client mỗi lần) để thử client; có thể gửi dữ liệu GET theo từng mảnh.

Dùng:  python3 tools/fake_kv_server.py <cổng> [--chunk N] [--delay S] [--reject]

  --chunk N  mỗi lần send chỉ N byte (mặc định gửi một lần)
  --delay S  nghỉ S giây giữa hai lần send (mặc định 0.002)
  --reject   PUT trả 409 STORAGE_FULL (client đúng phải báo lỗi và thoát mã khác 0)

Hiểu: PUT <tên> <n> + n byte, GET <tên>, QUIT. In ra từng lệnh nhận được và số byte dữ liệu.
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
delay = float(opt("--delay", 0.002))


def send(c, data):
    if chunk <= 0:
        c.sendall(data)
        return
    for i in range(0, len(data), chunk):
        c.sendall(data[i:i + chunk])
        time.sleep(delay)


store = {}
srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("0.0.0.0", port))
srv.listen(5)
print(f"fake_kv_server nghe ở cổng {port}")
while True:
    c, addr = srv.accept()
    c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    print("client", addr)
    buf = b""
    try:
        done = False
        while not done:
            while b"\n" not in buf:
                d = c.recv(65536)
                if not d:
                    raise ConnectionResetError
                buf += d
            line, buf = buf.split(b"\n", 1)
            w = line.decode(errors="replace").split(" ")
            if w[0] == "PUT" and len(w) == 3 and w[2].isdigit():
                n = int(w[2])
                while len(buf) < n:
                    d = c.recv(65536)
                    if not d:
                        raise ConnectionResetError
                    buf += d
                data, buf = buf[:n], buf[n:]
                print(f"  PUT {w[1]}: {n} byte, đầu {data[:12]!r}")
                if "--reject" in args:
                    send(c, b"409 STORAGE_FULL\n")
                else:
                    store[w[1]] = data
                    send(c, b"200 OK\n")
            elif w[0] == "GET" and len(w) == 2:
                if w[1] in store:
                    print(f"  GET {w[1]}: trả {len(store[w[1]])} byte")
                    send(c, b"200 %d\n" % len(store[w[1]]) + store[w[1]])
                else:
                    print(f"  GET {w[1]}: 404")
                    send(c, b"404 NOT_FOUND\n")
            elif w[0] == "QUIT":
                send(c, b"200 BYE\n")
                done = True
            else:
                print("  lệnh lạ:", repr(line))
                send(c, b"400 BAD_REQUEST\n")
    except (BrokenPipeError, ConnectionResetError):
        print("  client đã đóng kết nối")
    c.close()
