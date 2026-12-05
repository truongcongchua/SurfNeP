"""Sinh test cho io-bin-db. Chạy: python judge/judge.py gentests problems/io-bin-db
Oracle độc lập: mô hình danh sách hàng bằng Python + judge/runner/iosim.py (bố cục "<i24s4xdi4x", 48 byte)."""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "judge", "runner"))
import iosim  # noqa: E402

FMT = "<i24s4xdi4x"
SZ = 48
assert struct.calcsize(FMT) == SZ
ID = re.compile(r"^[0-9]{1,9}$")
BAL = re.compile(r"^-?[0-9]+(\.[0-9]+)?$")


def pack(i, name, bal, dele):
    return struct.pack(FMT, i, name.encode()[:23], bal, dele)


def unpack(b):
    i, nm, bal, d = struct.unpack(FMT, b)
    return [i, nm.split(b"\0")[0].decode("latin-1"), bal, d]


def respond(rows, line, emit):
    """Trả True nếu phải dừng (QUIT)."""
    t = [x for x in line.split(" ") if x]
    if not t:
        return False
    c = t[0]

    def live(i):
        return next((r for r in rows if not r[3] and r[0] == i), None)

    if c == "ADD":
        if len(t) != 4 or not ID.match(t[1]) or len(t[2]) > 23 or not BAL.match(t[3]):
            emit("ERR SYNTAX")
        elif live(int(t[1])):
            emit("ERR EXISTS")
        else:
            rows.append([int(t[1]), t[2], float(t[3]), 0])
            emit("OK")
    elif c == "GET":
        if len(t) != 2 or not ID.match(t[1]):
            emit("ERR SYNTAX")
        else:
            r = live(int(t[1]))
            emit("ERR NOTFOUND" if r is None else "OK %d %s %.2f" % (r[0], r[1], r[2]))
    elif c == "UPD":
        if len(t) != 3 or not ID.match(t[1]) or not BAL.match(t[2]):
            emit("ERR SYNTAX")
        else:
            r = live(int(t[1]))
            if r is None:
                emit("ERR NOTFOUND")
            else:
                r[2] = float(t[2])
                emit("OK")
    elif c == "DEL":
        if len(t) != 2 or not ID.match(t[1]):
            emit("ERR SYNTAX")
        else:
            r = live(int(t[1]))
            if r is None:
                emit("ERR NOTFOUND")
            else:
                r[3] = 1
                emit("OK")
    elif c == "COUNT":
        emit("ERR SYNTAX" if len(t) != 1 else "OK %d" % sum(1 for r in rows if not r[3]))
    elif c == "LIST":
        if len(t) != 1:
            emit("ERR SYNTAX")
        else:
            lv = [r for r in rows if not r[3]]
            emit("OK %d" % len(lv))
            for r in lv:
                emit("%d %s %.2f" % (r[0], r[1], r[2]))
    elif c == "COMPACT":
        if len(t) != 1:
            emit("ERR SYNTAX")
        else:
            removed = sum(1 for r in rows if r[3])
            rows[:] = [r for r in rows if not r[3]]
            emit("OK %d" % removed)
    elif c == "QUIT":
        if len(t) != 1:
            emit("ERR SYNTAX")
        else:
            emit("BYE")
            return True
    else:
        emit("ERR UNKNOWN")
    return False


class Sim(iosim.Sim):
    def command(self, line, f, quiet):
        c = f[0]
        if c == "MKB":
            n = int(f[2])
            self.create(f[1], b"".join(pack(i + 1, "u%d" % i, i * 2.5, 0) for i in range(n)))
            return 0
        if c == "DUMP":
            if f[1] not in self.files:
                self.emit("DUMP %s MISSING" % f[1])
                return 0
            d = self.files[f[1]]
            self.emit("SIZE %d" % len(d))
            for k in range(len(d) // SZ):
                r = unpack(d[k * SZ:(k + 1) * SZ])
                self.emit("row %d: %d %s %.2f %d" % (k, r[0], r[1], r[2], r[3]))
            if len(d) % SZ:
                self.emit("TAIL %d" % (len(d) % SZ))
            return 0
        if c == "RUN":
            path, cmdf = f[1], f[2]
            if path not in self.files and not self.can_create(path):
                if not quiet:
                    self.emit("ret=-1")
                return -1
            data = self.files.get(path, b"")
            rows = [unpack(data[k * SZ:(k + 1) * SZ]) for k in range(len(data) // SZ)]
            out = (lambda s: None) if quiet else self.emit
            for ln in self.files[cmdf].decode("latin-1").split("\n"):
                if respond(rows, ln.rstrip("\r"), out):
                    break
            self.files[path] = b"".join(pack(*r) for r in rows)
            self.modes.setdefault(path, 0o644)
            ret = sum(1 for r in rows if not r[3])
            if not quiet:
                self.emit("ret=%d" % ret)
            return ret
        raise ValueError(line)


def expected(data):
    return Sim().run(data)


def W(name, data):
    return "W %s %s\n" % (name, iosim.hexs(data if isinstance(data, bytes) else data.encode()))


def run(db, cmds, eol="\n", dump=True):
    text = "".join(c + eol for c in cmds)
    return W("cmds.in", text) + "RUN %s cmds.in\n" % db + ("DUMP %s\nEXISTS %s.tmp\n" % (db, db) if dump else "")


def generate(rng):
    T = []
    T.append(("basic_example", "MKB db.bin 3\n" + run("db.bin", ["DEL 2", "ADD 2 mid 9", "GET 2", "LIST", "COMPACT", "COUNT"])))
    T.append(("basic_add_get", run("db.bin", ["ADD 1 an 10.5", "ADD 2 binh -3", "GET 1", "GET 2", "GET 3", "COUNT"])))
    T.append(("basic_upd_in_place", "MKB db.bin 5\n" + run("db.bin", ["UPD 3 99.5", "GET 3", "GET 2", "GET 4", "UPD 77 1"])))
    T.append(("basic_del_marks_only", "MKB db.bin 5\n" + run("db.bin", ["DEL 3", "GET 3", "COUNT", "LIST", "DEL 3"])))
    T.append(("basic_compact_removes", "MKB db.bin 6\n" + run("db.bin", ["DEL 1", "DEL 4", "DEL 6", "COMPACT", "COUNT", "LIST"])))
    T.append(("basic_quit_stops", "MKB db.bin 2\n" + run("db.bin", ["GET 1", "QUIT", "DEL 1", "ADD 9 x 1"])))
    T.append(("basic_eof_without_quit", "MKB db.bin 2\n" + run("db.bin", ["DEL 1", "ADD 9 x 1"])))
    T.append(("basic_two_runs_persist", "MKB db.bin 2\n" + run("db.bin", ["ADD 5 five 5", "DEL 1"]) + run("db.bin", ["GET 5", "GET 1", "COUNT", "ADD 6 six 6"])))
    T.append(("edge_db_missing_created_empty", run("nofile.db", [])))
    T.append(("edge_db_missing_then_add", run("nofile.db", ["COUNT", "ADD 1 a 1", "GET 1"])))
    T.append(("edge_db_empty_file", W("db.bin", b"") + run("db.bin", ["COUNT", "LIST", "GET 1", "COMPACT"])))
    T.append(("edge_list_empty_db", run("db.bin", ["LIST", "COUNT", "COMPACT"])))
    T.append(("edge_unwritable_path", W("cmds.in", b"ADD 1 a 1\nGET 1\n") + "RUN nodir/x.db cmds.in\nEXISTS nodir/x.db\n"))
    T.append(("edge_add_duplicate_live", "MKB db.bin 3\n" + run("db.bin", ["ADD 2 dup 1", "ADD 4 new 1", "ADD 4 again 2", "COUNT"])))
    T.append(("edge_add_reuses_deleted_id", "MKB db.bin 3\n" + run("db.bin", ["DEL 2", "ADD 2 again 7", "GET 2", "LIST", "DEL 2", "GET 2", "ADD 2 third 8", "LIST"])))
    T.append(("edge_upd_deleted_not_found", "MKB db.bin 3\n" + run("db.bin", ["DEL 2", "UPD 2 5", "GET 2"])))
    T.append(("edge_del_twice", "MKB db.bin 3\n" + run("db.bin", ["DEL 2", "DEL 2", "COUNT"])))
    T.append(("edge_compact_nothing_deleted", "MKB db.bin 4\n" + run("db.bin", ["COMPACT", "COMPACT", "COUNT"])))
    T.append(("edge_compact_all_deleted", "MKB db.bin 3\n" + run("db.bin", ["DEL 1", "DEL 2", "DEL 3", "COMPACT", "COUNT", "LIST", "ADD 1 x 1", "COUNT"])))
    T.append(("edge_compact_then_more_commands", "MKB db.bin 5\n" + run("db.bin", ["DEL 2", "COMPACT", "UPD 3 33", "ADD 9 nine 9", "DEL 5", "GET 3", "GET 9", "COMPACT", "LIST"])))
    T.append(("edge_compact_twice_in_a_row", "MKB db.bin 4\n" + run("db.bin", ["DEL 4", "COMPACT", "COMPACT", "LIST"])))
    T.append(("edge_compact_leaves_no_tmp", "MKB db.bin 4\n" + run("db.bin", ["DEL 1", "COMPACT"]) + "EXISTS db.bin.tmp\n"))
    T.append(("edge_name_lengths", run("db.bin", ["ADD 1 %s 5" % ("n" * 23), "ADD 2 %s 5" % ("n" * 24), "GET 1", "GET 2", "LIST"])))
    T.append(("edge_id_forms", run("db.bin", ["ADD 0 zero 1", "ADD 999999999 big 1", "ADD 1000000000 toobig 1", "ADD -1 neg 1", "ADD +1 plus 1", "ADD 1.5 dot 1",
                                              "ADD abc x 1", "GET 0", "GET 999999999", "GET 1000000000", "GET -1", "DEL x", "UPD 1x 5"])))
    T.append(("edge_balance_forms", run("db.bin", ["ADD 1 a 12", "ADD 2 b -12", "ADD 3 c 0.5", "ADD 4 d -0.125", "ADD 5 e 007.5", "ADD 6 f 12abc", "ADD 7 g 1.2.3",
                                                   "ADD 8 h -", "ADD 9 i abc", "ADD 11 k .5", "UPD 1 x1", "UPD 1 -", "GET 1", "GET 2", "GET 3", "GET 4", "GET 5"])))
    T.append(("edge_balance_rounding", run("db.bin", ["ADD 1 a 0.125", "ADD 2 b 2.675", "ADD 3 c 1.005", "ADD 4 d 0.005", "ADD 5 e 9.995", "ADD 6 f -0.004", "LIST"])))
    T.append(("edge_syntax_errors", "MKB db.bin 2\n" + run("db.bin", ["ADD", "ADD 1", "ADD 1 a", "ADD 1 a 2 3", "GET", "GET 1 2", "UPD", "UPD 1", "UPD 1 2 3", "DEL", "DEL 1 2",
                                                                   "COUNT x", "LIST x", "COMPACT x", "QUIT x", "COUNT"])))
    T.append(("edge_unknown_commands", run("db.bin", ["get 1", "Add 1 a 1", "HELLO", "ADDX 1 a 1", "?", "123", "COUNTT", "count"])))
    T.append(("edge_blank_lines_and_spaces", "MKB db.bin 2\n" + run("db.bin", ["", "   ", "GET    1", "UPD   2   5.5", "", "ADD  7   seven   7", "LIST"])))
    T.append(("edge_crlf_commands", "MKB db.bin 3\n" + run("db.bin", ["GET 1", "DEL 2", "ADD 8 eight 8", "COUNT", "LIST", "COMPACT", "QUIT"], eol="\r\n")))
    T.append(("edge_last_command_no_newline", "MKB db.bin 3\n" + W("cmds.in", b"DEL 1\nGET 2") + "RUN db.bin cmds.in\nDUMP db.bin\n"))
    T.append(("edge_empty_commands_file", "MKB db.bin 3\n" + W("cmds.in", b"") + "RUN db.bin cmds.in\nDUMP db.bin\n"))
    T.append(("edge_run_keeps_untouched_rows", "MKB db.bin 50\n" + run("db.bin", ["UPD 25 1", "GET 25", "GET 26", "GET 24"])))
    T.append(("edge_ids_not_sorted", run("db.bin", ["ADD 50 a 1", "ADD 10 b 2", "ADD 30 c 3", "DEL 10", "ADD 5 d 4", "LIST", "COMPACT", "LIST"])))
    # rò fd
    T.append(("robust_repeat_300_runs", "MKB db.bin 3\n" + W("cmds.in", b"GET 2\nUPD 3 7\n") + "REPEAT 300 RUN db.bin cmds.in\nRUN db.bin cmds.in\nDUMP db.bin\n"))
    T.append(("robust_repeat_300_runs_missing_db", W("cmds.in", b"COUNT\n") + "REPEAT 300 RUN nofile.db cmds.in\nDUMP nofile.db\n"))
    T.append(("robust_repeat_300_runs_unwritable", W("cmds.in", b"ADD 1 a 1\n") + "REPEAT 300 RUN nodir/x.db cmds.in\n"))
    T.append(("robust_repeat_100_compacts", "MKB db.bin 4\n" + W("cmds.in", b"DEL 1\nCOMPACT\nADD 1 back 1\n") + "REPEAT 100 RUN db.bin cmds.in\nDUMP db.bin\nEXISTS db.bin.tmp\n"))
    # ngẫu nhiên so với mô hình
    for k in range(5):
        n0 = rng.randint(0, 12)
        cmds = []
        for _ in range(rng.randint(40, 150)):
            i = rng.randint(1, 20)
            kind = rng.randrange(10)
            if kind == 0:
                cmds.append("ADD %d n%d %d.%d" % (i, i, rng.randint(-5, 99), rng.randint(0, 99)))
            elif kind == 1:
                cmds.append("GET %d" % i)
            elif kind == 2:
                cmds.append("UPD %d %d.5" % (i, rng.randint(-5, 99)))
            elif kind == 3:
                cmds.append("DEL %d" % i)
            elif kind == 4:
                cmds.append(rng.choice(["COUNT", "LIST"]))
            elif kind == 5 and rng.random() < 0.4:
                cmds.append("COMPACT")
            elif kind == 6:
                cmds.append(rng.choice(["", "GET", "ADD 1", "DEL x", "FOO", "UPD 1 x", "ADD 1 a b", "COUNT 1"]))
            else:
                cmds.append("GET %d" % i)
        if rng.random() < 0.4:
            cmds.append("QUIT")
        T.append((f"robust_random_{k}", "MKB db.bin %d\n" % n0 + run("db.bin", cmds)))
    # tệp lớn: phải thao tác trực tiếp trên tệp
    cmds = []
    for _ in range(1500):
        i = rng.randint(1, 22000)
        kind = rng.randrange(6)
        cmds.append(["GET %d" % i, "GET %d" % i, "UPD %d %d.25" % (i, rng.randint(0, 99)), "DEL %d" % rng.randint(1, 20000), "ADD %d big%d 1" % (i, i), "COUNT"][kind])
    cmds.append("COMPACT")
    T.append(("stress_20000_rows_1500_commands", "MKB big.db 20000\n" + run("big.db", cmds)))
    return T
