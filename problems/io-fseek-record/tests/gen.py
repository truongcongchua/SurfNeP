"""Sinh test cho io-fseek-record. Chạy: python judge/judge.py gentests problems/io-fseek-record
Oracle độc lập: judge/runner/iosim.py + module struct của Python (bố cục "<i24s4xd", 40 byte)."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "judge", "runner"))
import iosim  # noqa: E402

FMT = "<i24s4xd"
SZ = 40


def pack(i, name, bal):
    return struct.pack(FMT, i, name.encode()[:23], bal)


def unpack(b):
    i, nm, bal = struct.unpack(FMT, b)
    return i, nm.split(b"\0")[0].decode("latin-1"), bal


class Sim(iosim.Sim):
    def command(self, line, f, quiet):
        c = f[0]
        if c == "MK":
            n = int(f[2])
            self.create(f[1], b"".join(pack(i, "n%d" % i, i * 1.5) for i in range(n)))
            return 0
        if c == "COUNT":
            ret = -1 if f[1] not in self.files else len(self.files[f[1]]) // SZ
            if not quiet:
                self.emit("ret=%d" % ret)
            return ret
        if c == "GETR":
            path, idx = f[1], int(f[2])
            ret, rec = -1, None
            if path in self.files:
                data = self.files[path]
                if 0 <= idx < len(data) // SZ:
                    ret, rec = 0, unpack(data[idx * SZ:(idx + 1) * SZ])
            if not quiet:
                self.emit("ret=%d" % ret)
                if rec:
                    self.emit("rec: %d %s %.2f" % rec)
            return ret
        if c == "PUTR":
            path, idx = f[1], int(f[2])
            ret = -1
            if path in self.files:
                data = self.files[path]
                if 0 <= idx <= len(data) // SZ:
                    off = idx * SZ
                    self.files[path] = data[:off] + pack(int(f[3]), f[4], float(f[5])) + data[off + SZ:]
                    ret = 0
            if not quiet:
                self.emit("ret=%d" % ret)
            return ret
        raise ValueError(line)


def expected(data):
    return Sim().run(data)


def W(name, data):
    return "W %s %s\n" % (name, iosim.hexs(data))


def generate(rng):
    T = []
    T.append(("basic_count_and_get", "MK f.bin 5\nCOUNT f.bin\nGETR f.bin 0\nGETR f.bin 2\nGETR f.bin 4\n"))
    T.append(("basic_put_middle", "MK f.bin 5\nPUTR f.bin 2 99 zed 7.25\nGETR f.bin 2\nGETR f.bin 1\nGETR f.bin 3\nCOUNT f.bin\nHASH f.bin\n"))
    T.append(("basic_put_first_and_last", "MK f.bin 4\nPUTR f.bin 0 10 first 1.5\nPUTR f.bin 3 11 last 2.5\nHASH f.bin\nGETR f.bin 0\nGETR f.bin 3\n"))
    T.append(("basic_append_at_count", "MK f.bin 3\nPUTR f.bin 3 77 newrec 9.5\nCOUNT f.bin\nGETR f.bin 3\nHASH f.bin\n"))
    T.append(("edge_count_missing_file", "COUNT nofile.bin\n"))
    T.append(("edge_count_empty_file", "MK f.bin 0\nCOUNT f.bin\nEXISTS f.bin\n"))
    T.append(("edge_count_partial_tail", "GEN f.bin 100 3\nCOUNT f.bin\n"))
    T.append(("edge_count_exact_multiples", "".join("MK f.bin %d\nCOUNT f.bin\n" % n for n in (1, 2, 7, 100))))
    T.append(("edge_count_39_40_41_bytes", "".join("GEN f.bin %d 5\nCOUNT f.bin\n" % n for n in (39, 40, 41, 79, 80, 81))))
    T.append(("edge_get_out_of_range", "MK f.bin 3\nGETR f.bin 3\nGETR f.bin 4\nGETR f.bin 100\nGETR f.bin -1\nGETR f.bin -100\n"))
    T.append(("edge_get_missing_file", "GETR nofile.bin 0\n"))
    T.append(("edge_get_empty_file", "MK f.bin 0\nGETR f.bin 0\n"))
    part = pack(1, "a", 1.5) + pack(2, "b", 2.5) + bytes(range(1, 21))
    T.append(("edge_get_partial_tail_not_a_record", W("f.bin", part) + "GETR f.bin 1\nGETR f.bin 2\nCOUNT f.bin\n"))
    T.append(("edge_put_out_of_range", "MK f.bin 3\nPUTR f.bin 4 1 x 1\nPUTR f.bin 5 1 x 1\nPUTR f.bin -1 1 x 1\nPUTR f.bin 100 1 x 1\nCOUNT f.bin\nHASH f.bin\n"))
    T.append(("edge_put_missing_file_not_created", "PUTR nofile.bin 0 1 x 1\nEXISTS nofile.bin\n"))
    T.append(("edge_put_into_empty_file_appends", "MK f.bin 0\nPUTR f.bin 0 5 only 1.25\nCOUNT f.bin\nGETR f.bin 0\n"))
    T.append(("edge_put_keeps_size", "MK f.bin 10\nPUTR f.bin 5 1 a 1\nHASH f.bin\nPUTR f.bin 9 2 b 2\nHASH f.bin\n"))
    T.append(("edge_put_keeps_neighbours", "MK f.bin 6\nPUTR f.bin 3 -5 mid -2.5\nGETR f.bin 2\nGETR f.bin 3\nGETR f.bin 4\n"))
    T.append(("edge_put_same_index_twice", "MK f.bin 4\nPUTR f.bin 1 1 a 1\nPUTR f.bin 1 2 b 2\nGETR f.bin 1\nHASH f.bin\n"))
    T.append(("edge_append_many", "MK f.bin 2\n" + "".join("PUTR f.bin %d %d r%d %d.5\n" % (i, i, i, i) for i in range(2, 30)) + "COUNT f.bin\nGETR f.bin 29\nHASH f.bin\n"))
    T.append(("edge_put_over_partial_tail", "GEN f.bin 100 3\nPUTR f.bin 2 1 tail 1.5\nCOUNT f.bin\nHASH f.bin\n"))
    T.append(("edge_put_beyond_partial_tail", "GEN f.bin 100 3\nPUTR f.bin 3 1 tail 1.5\nHASH f.bin\n"))
    T.append(("edge_name_23_chars", "MK f.bin 2\nPUTR f.bin 1 1 %s 1.5\nGETR f.bin 1\n" % ("n" * 23)))
    T.append(("edge_files_are_independent", "MK a.bin 3\nMK b.bin 5\nPUTR a.bin 1 1 aa 1\nHASH a.bin\nHASH b.bin\nCOUNT a.bin\nCOUNT b.bin\n"))
    # rò fd
    T.append(("robust_repeat_300_count", "MK f.bin 3\nREPEAT 300 COUNT f.bin\nCOUNT f.bin\n"))
    T.append(("robust_repeat_300_get", "MK f.bin 3\nREPEAT 300 GETR f.bin 1\nGETR f.bin 1\n"))
    T.append(("robust_repeat_300_get_out_of_range", "MK f.bin 3\nREPEAT 300 GETR f.bin 9\nGETR f.bin 2\n"))
    T.append(("robust_repeat_300_put", "MK f.bin 3\nREPEAT 300 PUTR f.bin 1 5 x 1\nPUTR f.bin 1 6 y 2\nGETR f.bin 1\n"))
    T.append(("robust_repeat_300_put_out_of_range", "MK f.bin 3\nREPEAT 300 PUTR f.bin 9 5 x 1\nPUTR f.bin 1 6 y 2\nGETR f.bin 1\n"))
    T.append(("robust_flush_visible_immediately", "MK f.bin 3\nPUTR f.bin 1 5 x 1\nHASH f.bin\nPUTR f.bin 3 6 y 2\nHASH f.bin\n"))
    # tệp lớn: phải truy cập thẳng
    T.append(("stress_5000_records_random_access", "MK big.bin 5000\nCOUNT big.bin\nGETR big.bin 4999\nGETR big.bin 2500\nGETR big.bin 0\nPUTR big.bin 4999 -1 last 1.5\n"
              "PUTR big.bin 2500 -2 mid 2.5\nPUTR big.bin 5000 -3 appended 3.5\nCOUNT big.bin\nGETR big.bin 5000\nHASH big.bin\n"))
    ops = ["MK f.bin 20"]
    n = 20
    for _ in range(300):
        k = rng.randrange(4)
        idx = rng.randint(-2, n + 2)
        if k == 0:
            ops.append("GETR f.bin %d" % idx)
        elif k == 1:
            ops.append("PUTR f.bin %d %d r%d %d.25" % (idx, rng.randint(-9, 9), rng.randint(0, 99), rng.randint(0, 99)))
            if 0 <= idx <= n:
                n = max(n, idx + 1) if idx == n else n
        elif k == 2:
            ops.append("COUNT f.bin")
        else:
            ops.append("HASH f.bin")
    T.append(("robust_random_300_ops", "\n".join(ops) + "\n"))
    return T
