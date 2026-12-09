#!/usr/bin/env python3
"""Thử nhanh kho PUT/GET (cần python3).

Dùng:  python3 tools/blob_check.py <cổng> <chế-độ>

  binary    PUT khối có byte 0x00 / '\\n' / dòng giống lệnh, rồi GET về so sánh từng byte
  big       PUT rồi GET khối 65536 byte (giới hạn trên của đề) và 65537 byte (phải bị từ chối 400)
  leftover  client A gửi dở 'PUT x 5\\nab' rồi đóng; client B gửi 'GET x': B không được thấy dữ liệu của A
  leak      300 lượt kết nối - PUT nhỏ - ngắt liên tiếp: server có hết file descriptor không?
  full      PUT 101 tên khác nhau (kho chứa tối đa 100): tên thứ 101 phải 409 và lệnh sau đó vẫn đúng
"""
import socket
import sys

port = int(sys.argv[1])
mode = sys.argv[2] if len(sys.argv) > 2 else "binary"


def conn():
    s = socket.create_connection(("127.0.0.1", port), timeout=3)
    s.settimeout(3)
    return s


def read_line(s, buf):
    while b"\n" not in buf[0]:
        d = s.recv(65536)
        if not d:
            return None
        buf[0] += d
    line, buf[0] = buf[0].split(b"\n", 1)
    return line


def read_exact(s, buf, n):
    while len(buf[0]) < n:
        d = s.recv(65536)
        if not d:
            break
        buf[0] += d
    data, buf[0] = buf[0][:n], buf[0][n:]
    return data


def put(s, buf, name, data):
    s.sendall(b"PUT %s %d\n" % (name.encode(), len(data)) + data)
    return read_line(s, buf)


def get(s, buf, name):
    s.sendall(b"GET %s\n" % name.encode())
    head = read_line(s, buf)
    if head is None or not head.startswith(b"200 "):
        return head, None
    return head, read_exact(s, buf, int(head[4:]))


if mode == "binary":
    s = conn(); b = [b""]
    data = b"ab\x00cd\nGET a\nQUIT\n\r\n" + bytes(range(256))
    print("PUT ->", put(s, b, "a.bin", data))
    head, got = get(s, b, "a.bin")
    print("GET ->", head, "| giống hệt" if got == data else f"| SAI: gửi {len(data)} byte, nhận {None if got is None else len(got)} byte")
elif mode == "big":
    for n in (65536, 65537):
        s = conn(); b = [b""]
        data = bytes((i * 7) % 256 for i in range(n))
        r = put(s, b, "big", data)
        print(f"PUT {n} byte ->", r)
        if r == b"200 OK":
            head, got = get(s, b, "big")
            print("   GET ->", head, "| giống hệt" if got == data else "| SAI")
elif mode == "leftover":
    a = conn(); a.sendall(b"PUT x 5\nab"); a.close()
    import time; time.sleep(0.2)
    s = conn(); b = [b""]
    s.sendall(b"GET x\n")
    print("client B: GET x ->", read_line(s, b), "(đúng ra: 404 NOT_FOUND)")
elif mode == "leak":
    bad = 0
    for i in range(300):
        try:
            s = conn(); b = [b""]
            r = put(s, b, "k", b"v")
            s.close()
            if r != b"200 OK":
                print(f"lượt {i}: {r!r}"); bad += 1; break
        except OSError as e:
            print(f"lượt {i}: lỗi {e}"); bad += 1; break
    print("300 lượt đều ổn" if not bad else "có lỗi")
elif mode == "full":
    s = conn(); b = [b""]
    for i in range(101):
        r = put(s, b, f"n{i}", b"xyz")
        if i in (0, 99, 100):
            print(f"PUT n{i} ->", r)
    print("GET n0 ->", (s.sendall(b"GET n0\n"), read_line(s, b))[1], "(đúng ra: 200 3)")
else:
    print(__doc__)
