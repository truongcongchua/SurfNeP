"""Mô phỏng Python của harness nhóm bài "luyện đọc ghi" (problems/io-*): oracle độc lập với solution.c.

Dùng trong tests/gen.py (chạy trên host, không vào container chấm). Harness C đọc một kịch bản, mỗi dòng một lệnh;
lớp Sim chạy cùng kịch bản trên một hệ tệp trong bộ nhớ rồi trả về đúng chuỗi mà harness phải in.
Lệnh chung: W, GEN, CAT, HASH, EXISTS, MODE, RM, REPEAT. Lớp con hiện thực `command()` cho lệnh riêng của bài.
"""

MASK64 = 0xFFFFFFFFFFFFFFFF


def show(b):
    out = []
    for c in b:
        if c == 10:
            out.append("\\n")
        elif c == 13:
            out.append("\\r")
        elif c == 0:
            out.append("\\0")
        elif c < 32 or c > 126:
            out.append("\\x%02x" % c)
        else:
            out.append(chr(c))
    return "".join(out)


def fnv(b):
    h = 1469598103934665603
    for x in b:
        h ^= x
        h = (h * 1099511628211) & MASK64
    return h


def gen_bytes(n, seed):
    x = seed & 0xFFFFFFFF
    out = bytearray()
    for _ in range(n):
        x = (x * 1103515245 + 12345) & 0xFFFFFFFF
        out.append((x >> 16) & 0xFF)
    return bytes(out)


def hexs(b):
    return b.hex() if b else "-"


class Sim:
    def __init__(self):
        self.files = {}
        self.modes = {}
        self.out = []

    # ---- hệ tệp: tên có '/' coi như nằm trong thư mục không tồn tại ----
    def can_create(self, name):
        return "/" not in name

    def create(self, name, data=b""):
        if not self.can_create(name):
            return False
        if name not in self.files:
            self.modes[name] = 0o644
        self.files[name] = data
        return True

    def emit(self, text):
        self.out.append(text)

    # ---- chạy kịch bản ----
    def run(self, script):
        for line in script.decode("latin-1").split("\n"):
            line = line.rstrip("\r")
            if line:
                self.exec(line, False)
        return "".join(o + "\n" for o in self.out)

    def exec(self, line, quiet):
        f = line.split(" ")
        c = f[0]
        if c == "W":
            self.create(f[1], bytes.fromhex(f[2]) if f[2] != "-" else b"")
            return 0
        if c == "GEN":
            self.create(f[1], gen_bytes(int(f[2]), int(f[3])))
            return 0
        if c == "CAT":
            if f[1] in self.files:
                d = self.files[f[1]]
                self.emit("FILE %s %d: %s" % (f[1], len(d), show(d)))
            else:
                self.emit("FILE %s MISSING" % f[1])
            return 0
        if c == "HASH":
            if f[1] in self.files:
                d = self.files[f[1]]
                self.emit("FILE %s %d hash=%016x" % (f[1], len(d), fnv(d)))
            else:
                self.emit("FILE %s MISSING" % f[1])
            return 0
        if c == "EXISTS":
            self.emit("EXISTS %s %d" % (f[1], 1 if f[1] in self.files else 0))
            return 0
        if c == "MODE":
            if f[1] in self.files:
                self.emit("MODE %s %03o" % (f[1], self.modes.get(f[1], 0o644)))
            else:
                self.emit("MODE %s MISSING" % f[1])
            return 0
        if c == "RM":
            self.files.pop(f[1], None)
            return 0
        if c == "REPEAT":
            times, rest = int(f[1]), " ".join(f[2:])
            first = last = 0
            for i in range(times):
                last = self.exec(rest, True)
                if i == 0:
                    first = last
            self.emit("REPEAT %d first=%d last=%d" % (times, first, last))
            return 0
        return self.command(line, f, quiet)

    def command(self, line, f, quiet):
        raise NotImplementedError(line)
