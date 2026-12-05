"""Sinh test cho io-struct-bin. Chạy: python judge/judge.py gentests problems/io-struct-bin
Oracle độc lập: judge/runner/iosim.py + module struct của Python (bố cục "<i24s4xd", 40 byte)."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "judge", "runner"))
import iosim  # noqa: E402

FMT = "<i24s4xd"
SZ = struct.calcsize(FMT)
assert SZ == 40


def pack(i, name, bal):
    return struct.pack(FMT, i, name.encode()[:23], bal)


def unpack(b):
    i, nm, bal = struct.unpack(FMT, b)
    return i, nm.split(b"\0")[0].decode("latin-1"), bal


class Sim(iosim.Sim):
    def __init__(self, stdin_lines):
        super().__init__()
        self.stdin_lines = stdin_lines

    def command(self, line, f, quiet):
        c = f[0]
        if c == "SAVE":
            path, n = f[1], int(f[2])
            recs = [self.stdin_lines.pop(0).split() for _ in range(n)]
            if not self.can_create(path):
                ret = -1
            else:
                self.create(path, b"".join(pack(int(r[0]), r[1], float(r[2])) for r in recs))
                ret = n
            if not quiet:
                self.emit("ret=%d" % ret)
            return ret
        if c == "LOAD":
            path, mx = f[1], int(f[2])
            if path not in self.files:
                if not quiet:
                    self.emit("ret=-1")
                return -1
            data = self.files[path]
            cnt = min(mx, len(data) // SZ)
            if not quiet:
                self.emit("ret=%d" % cnt)
                for k in range(cnt):
                    i, nm, bal = unpack(data[k * SZ:(k + 1) * SZ])
                    self.emit("%d: %d %s %.2f" % (k, i, nm, bal))
            return cnt
        raise ValueError(line)


def expected(data):
    lines = data.decode("latin-1").split("\n")
    out_script, recs = [], []
    i = 0
    while i < len(lines):
        ln = lines[i].rstrip("\r")
        out_script.append(ln)
        if ln.startswith("SAVE "):
            n = int(ln.split()[2])
            recs.extend(l.rstrip("\r") for l in lines[i + 1:i + 1 + n])
            i += n
        i += 1
    return Sim(recs).run("\n".join(out_script).encode("latin-1"))


def save_cmd(path, recs):
    return "SAVE %s %d\n" % (path, len(recs)) + "".join("%d %s %s\n" % r for r in recs)


def W(name, data):
    return "W %s %s\n" % (name, iosim.hexs(data))


def rname(rng, n=None):
    return "".join(rng.choice("abcdefghijklmnopqrstuvwxyzABCDEFGH_0123456789") for _ in range(n or rng.randint(1, 12)))


def rrec(rng):
    return (rng.randint(-1000, 100000), rname(rng, rng.randint(1, 23)), rng.choice(["0", "-3", "100.5", "2.75", "%d.%d" % (rng.randint(0, 99999), rng.randint(0, 99)), "-0.125"]))


def generate(rng):
    T = []
    recs = [(1, "An", "100.5"), (2, "Binh", "-3"), (3, "Cuc", "2.75")]
    T.append(("basic_save_then_hash", save_cmd("r.bin", recs) + "HASH r.bin\n"))
    T.append(("basic_save_then_load", save_cmd("r.bin", recs) + "LOAD r.bin 10\n"))
    T.append(("basic_save_one", save_cmd("r.bin", recs[:1]) + "HASH r.bin\nLOAD r.bin 1\n"))
    T.append(("edge_save_zero", save_cmd("r.bin", []) + "HASH r.bin\nLOAD r.bin 5\n"))
    T.append(("edge_save_overwrites_longer", W("r.bin", b"\x07" * 1000) + save_cmd("r.bin", recs[:1]) + "HASH r.bin\n"))
    T.append(("edge_save_unwritable", save_cmd("nodir/r.bin", recs[:1]) + "EXISTS nodir/r.bin\n"))
    T.append(("edge_load_missing_file", "LOAD nofile.bin 5\n"))
    T.append(("edge_load_empty_file", W("r.bin", b"") + "LOAD r.bin 5\n"))
    T.append(("edge_load_shorter_than_record", W("r.bin", bytes(range(1, 11))) + "LOAD r.bin 5\n"))
    T.append(("edge_load_39_bytes", W("r.bin", pack(1, "A", 1.5)[:39]) + "LOAD r.bin 5\n"))
    T.append(("edge_load_40_bytes", W("r.bin", pack(1, "A", 1.5)) + "LOAD r.bin 5\n"))
    T.append(("edge_load_41_bytes", W("r.bin", pack(1, "A", 1.5) + b"\x01") + "LOAD r.bin 5\n"))
    T.append(("edge_load_partial_tail_dropped", W("r.bin", pack(1, "A", 1.5) + pack(2, "B", 2.5) + bytes(range(20))) + "LOAD r.bin 10\n"))
    T.append(("edge_load_max_zero", W("r.bin", pack(1, "A", 1.5)) + "LOAD r.bin 0\n"))
    T.append(("edge_load_max_one", W("r.bin", pack(1, "A", 1.5) + pack(2, "B", 2.5)) + "LOAD r.bin 1\n"))
    T.append(("edge_load_exactly_max", W("r.bin", b"".join(pack(i, "n%d" % i, i * 0.5) for i in range(5))) + "LOAD r.bin 5\n"))
    T.append(("edge_load_more_than_max", W("r.bin", b"".join(pack(i, "n%d" % i, i * 0.5) for i in range(50))) + "LOAD r.bin 7\n"))
    T.append(("edge_load_fewer_than_max", W("r.bin", pack(1, "A", 1.5)) + "LOAD r.bin 100\n"))
    T.append(("edge_name_23_chars", save_cmd("r.bin", [(1, "n" * 23, "1.5")]) + "HASH r.bin\nLOAD r.bin 3\n"))
    T.append(("edge_negative_and_big_values", save_cmd("r.bin", [(-1, "neg", "-1000.25"), (2147483647, "max", "99999999.99"), (-2147483648, "min", "-0.5"), (0, "z", "0")]) + "HASH r.bin\nLOAD r.bin 10\n"))
    T.append(("edge_save_twice_replaces", save_cmd("r.bin", recs) + save_cmd("r.bin", recs[:1]) + "HASH r.bin\n"))
    T.append(("edge_size_of_file_is_n_times_40", "".join(save_cmd("r%d.bin" % n, [(i, "x", "1") for i in range(n)]) + "HASH r%d.bin\n" % n for n in (1, 2, 5, 33))))
    T.append(("robust_repeat_300_load", save_cmd("r.bin", recs) + "REPEAT 300 LOAD r.bin 10\nLOAD r.bin 10\n"))
    T.append(("robust_repeat_300_load_missing", "REPEAT 300 LOAD nofile.bin 5\n"))
    T.append(("robust_flush_visible_immediately", save_cmd("r.bin", recs) + "HASH r.bin\n"))
    for k in range(3):
        rr = [rrec(rng) for _ in range(rng.randint(1, 40))]
        T.append((f"robust_random_{k}", save_cmd("r.bin", rr) + "HASH r.bin\nLOAD r.bin %d\n" % rng.randint(0, 50)))
    big = [rrec(rng) for _ in range(20000)]
    T.append(("stress_save_20000_then_load_100", save_cmd("big.bin", big) + "HASH big.bin\nLOAD big.bin 100\n"))
    T.append(("stress_load_20000_records_file", W("big.bin", b"".join(pack(i, "u%d" % i, i * 0.25) for i in range(20000))) + "LOAD big.bin 20000\nHASH big.bin\n"))
    return T
