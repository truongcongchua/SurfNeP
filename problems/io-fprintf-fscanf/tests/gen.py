"""Sinh test cho io-fprintf-fscanf. Chạy: python judge/judge.py gentests problems/io-fprintf-fscanf
Oracle độc lập: judge/runner/iosim.py."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "judge", "runner"))
import iosim  # noqa: E402

INT = re.compile(r"^[+-]?[0-9]+$")
FLT = re.compile(r"^[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)$")


def fmt(name, age, score):
    return "%s %d %.2f\n" % (name, age, float(score))


class Sim(iosim.Sim):
    def __init__(self, script_lines):
        super().__init__()
        self.stdin_lines = script_lines

    def command(self, line, f, quiet):
        c = f[0]
        if c == "SAVE":
            path, n = f[1], int(f[2])
            recs = [self.stdin_lines.pop(0).split() for _ in range(n)]
            if not self.can_create(path):
                ret = -1
            else:
                self.create(path, "".join(fmt(r[0], int(r[1]), r[2]) for r in recs).encode())
                ret = n
            if not quiet:
                self.emit("ret=%d" % ret)
            return ret
        if c == "APPEND":
            path = f[1]
            if not self.can_create(path):
                ret = -1
            else:
                self.create(path, self.files.get(path, b"") + fmt(f[2], int(f[3]), f[4]).encode())
                ret = 0
            if not quiet:
                self.emit("ret=%d" % ret)
            return ret
        if c == "LOAD":
            path, mx = f[1], int(f[2])
            if path not in self.files:
                if not quiet:
                    self.emit("ret=-1")
                return -1
            toks = self.files[path].decode("latin-1").split()
            recs = []
            i = 0
            while len(recs) < mx and i + 2 < len(toks) and INT.match(toks[i + 1]) and FLT.match(toks[i + 2]):
                recs.append((toks[i], int(toks[i + 1]), float(toks[i + 2])))
                i += 3
            if not quiet:
                self.emit("ret=%d" % len(recs))
                for k, (nm, ag, sc) in enumerate(recs):
                    self.emit("%d: %s %d %.2f" % (k, nm, ag, sc))
            return len(recs)
        raise ValueError(line)


def expected(data):
    lines = data.decode("latin-1").split("\n")
    # các dòng bản ghi của SAVE nằm ngay sau lệnh SAVE: tách riêng để mô phỏng đọc stdin của harness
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
    sim = Sim(recs)
    return sim.run("\n".join(out_script).encode("latin-1"))


def save_cmd(path, recs):
    return "SAVE %s %d\n" % (path, len(recs)) + "".join("%s %d %s\n" % r for r in recs)


def rname(rng, n=None):
    return "".join(rng.choice("abcdefghijklmnopqrstuvwxyzABCDEFGH_0123456789") for _ in range(n or rng.randint(1, 12)))


def rrec(rng):
    return (rname(rng), rng.randint(-5, 120), rng.choice(["0", "10", "7.5", "8.25", "%d.%02d" % (rng.randint(0, 10), rng.randint(0, 99)), "3.14159", "2.675", "0.125"]))


def W(name, text):
    return "W %s %s\n" % (name, iosim.hexs(text if isinstance(text, bytes) else text.encode()))


def generate(rng):
    T = []
    recs = [("An", 20, "8.5"), ("Binh", 21, "7.25"), ("Cuc", 22, "9")]
    T.append(("basic_save_then_cat", save_cmd("s.txt", recs) + "CAT s.txt\n"))
    T.append(("basic_save_then_load", save_cmd("s.txt", recs) + "LOAD s.txt 10\n"))
    T.append(("basic_append_creates_file", "APPEND s.txt An 20 8.5\nCAT s.txt\n"))
    T.append(("basic_append_keeps_old", save_cmd("s.txt", recs[:2]) + "APPEND s.txt Cuc 22 9\nCAT s.txt\nLOAD s.txt 10\n"))
    T.append(("basic_load_file_with_final_newline", W("s.txt", "An 20 8.50\nBinh 21 7.25\n") + "LOAD s.txt 10\n"))
    T.append(("basic_load_no_final_newline", W("s.txt", "An 20 8.50\nBinh 21 7.25") + "LOAD s.txt 10\n"))
    T.append(("edge_save_zero_records", save_cmd("s.txt", []) + "CAT s.txt\nLOAD s.txt 5\n"))
    T.append(("edge_save_overwrites_longer_old", W("s.txt", "Old 1 1.00\n" * 50) + save_cmd("s.txt", recs[:1]) + "CAT s.txt\n"))
    T.append(("edge_save_unwritable_path", save_cmd("nodir/s.txt", recs[:1]) + "EXISTS nodir/s.txt\n"))
    T.append(("edge_append_unwritable_path", "APPEND nodir/s.txt A 1 1\n"))
    T.append(("edge_load_missing_file", "LOAD nofile.txt 5\n"))
    T.append(("edge_load_empty_file", W("s.txt", b"") + "LOAD s.txt 5\n"))
    T.append(("edge_load_blank_lines_between", W("s.txt", "An 20 8.5\n\n\nBinh 21 7\n\n") + "LOAD s.txt 10\n"))
    T.append(("edge_load_stops_at_bad_age", W("s.txt", "An 20 8.5\nBinh abc 7\nCuc 22 9\n") + "LOAD s.txt 10\n"))
    T.append(("edge_load_stops_at_bad_score", W("s.txt", "An 20 8.5\nBinh 21 xyz\nCuc 22 9\n") + "LOAD s.txt 10\n"))
    T.append(("edge_load_stops_at_short_line", W("s.txt", "An 20 8.5\nBinh 21\nCuc 22 9\n") + "LOAD s.txt 10\n"))
    T.append(("edge_load_stops_at_name_only", W("s.txt", "An 20 8.5\nBinh\nCuc 22 9\n") + "LOAD s.txt 10\n"))
    T.append(("edge_load_first_record_bad", W("s.txt", "oops\nAn 20 8.5\n") + "LOAD s.txt 10\n"))
    T.append(("edge_load_max_zero", W("s.txt", "An 20 8.5\n") + "LOAD s.txt 0\n"))
    T.append(("edge_load_max_one", W("s.txt", "An 20 8.5\nBinh 21 7\n") + "LOAD s.txt 1\n"))
    T.append(("edge_load_exactly_max", W("s.txt", "An 20 8.5\nBinh 21 7\nCuc 22 9\n") + "LOAD s.txt 3\n"))
    T.append(("edge_load_more_than_max", W("s.txt", "".join("n%d %d 5.5\n" % (i, i) for i in range(50))) + "LOAD s.txt 7\n"))
    T.append(("edge_load_fewer_than_max", W("s.txt", "An 20 8.5\n") + "LOAD s.txt 100\n"))
    T.append(("edge_name_31_chars", save_cmd("s.txt", [("n" * 31, 1, "2.5")]) + "CAT s.txt\nLOAD s.txt 3\n"))
    T.append(("edge_negative_values", save_cmd("s.txt", [("A", -5, "-3.25"), ("B", 0, "0"), ("C", 100, "-0.004")]) + "CAT s.txt\nLOAD s.txt 5\n"))
    T.append(("edge_rounding", save_cmd("s.txt", [("A", 1, "0.125"), ("B", 2, "2.675"), ("C", 3, "1.005"), ("D", 4, "0.005"), ("E", 5, "9.995")]) + "CAT s.txt\n"))
    T.append(("edge_append_many_then_load", "".join("APPEND s.txt p%d %d %d.5\n" % (i, i, i) for i in range(30)) + "LOAD s.txt 100\n"))
    T.append(("edge_save_then_append_then_save", save_cmd("s.txt", recs) + "APPEND s.txt Dung 23 6\n" + save_cmd("s.txt", recs[:1]) + "CAT s.txt\n"))
    # rò fd
    T.append(("robust_repeat_300_load", W("s.txt", "An 20 8.5\nBinh 21 7\n") + "REPEAT 300 LOAD s.txt 10\nLOAD s.txt 10\n"))
    T.append(("robust_repeat_300_load_missing", "REPEAT 300 LOAD nofile.txt 5\n"))
    T.append(("robust_repeat_300_append", "REPEAT 300 APPEND s.txt A 1 1\nLOAD s.txt 1000\n"))
    T.append(("robust_flush_visible_immediately", save_cmd("s.txt", recs) + "CAT s.txt\nAPPEND s.txt X 1 2\nCAT s.txt\n"))
    # lớn
    big = [rrec(rng) for _ in range(3000)]
    T.append(("stress_save_3000_then_load", save_cmd("big.txt", big) + "HASH big.txt\nLOAD big.txt 5000\n"))
    T.append(("stress_load_3000_max_100", save_cmd("big.txt", big) + "LOAD big.txt 100\n"))
    for k in range(3):
        rr = [rrec(rng) for _ in range(rng.randint(1, 40))]
        T.append((f"robust_random_{k}", save_cmd("r.txt", rr) + "APPEND r.txt %s %d %s\n" % rrec(rng) + "CAT r.txt\nLOAD r.txt %d\n" % rng.randint(0, 50)))
    return T
