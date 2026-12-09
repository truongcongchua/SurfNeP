#!/usr/bin/env python3
"""Kiểm tra nhanh một server echo.

Dùng:  python3 tools/echo_check.py 9000 binary      # gửi 00 FF 41 ..., so với những gì nhận về
       python3 tools/echo_check.py 9000 second      # client thứ hai có được phục vụ sau khi client thứ nhất đóng?
       python3 tools/echo_check.py 9000 many [N]    # N lượt kết nối-ngắt liên tiếp (mặc định 300): server có rò fd?
"""
import socket
import sys

port = int(sys.argv[1])
mode = sys.argv[2] if len(sys.argv) > 2 else "binary"


def connect(timeout=2.0):
    s = socket.create_connection(("127.0.0.1", port), timeout=timeout)
    return s


def roundtrip(s, data):
    s.sendall(data)
    got = b""
    try:
        while len(got) < len(data):
            part = s.recv(len(data) - len(got))
            if not part:
                break
            got += part
    except socket.timeout:
        pass
    return got


if mode == "binary":
    data = bytes([0x00, 0xFF, 0x41, 0x00, 0x42, 0x0A])
    s = connect()
    got = roundtrip(s, data)
    print("gửi :", data.hex(" "))
    print("nhận:", got.hex(" "))
    print("ĐÚNG" if got == data else "SAI: server phải echo nguyên vẹn từng byte")
elif mode == "second":
    a = connect()
    print("client A:", roundtrip(a, b"A\n"))
    a.close()
    b = connect()
    print("client B:", roundtrip(b, b"B\n"), "(rỗng nghĩa là B không được phục vụ)")
elif mode == "many":
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 300
    for i in range(n):
        try:
            s = connect()
            got = roundtrip(s, b"x\n")
            s.close()
            if got != b"x\n":
                print(f"lượt {i + 1}: nhận {got!r}, mong đợi b'x\\n'")
                break
        except OSError as e:
            print(f"lượt {i + 1}: lỗi {e}")
            break
    else:
        print(f"{n} lượt đều ổn")
else:
    print(__doc__)
