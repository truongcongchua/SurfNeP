"""Sinh test cho io-text-db. Chạy: python judge/judge.py gentests problems/io-text-db
Oracle độc lập: judge/runner/iosim.py + mô hình từ điển Python (không dùng cách của solution.c)."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "judge", "runner"))
import iosim  # noqa: E402

BAL = re.compile(r"^-?[0-9]+$")
MAXU = 1000


def load(text):
    accs = []
    for ln in text.decode("latin-1").split("\n"):
        f = ln.split()
        if len(f) == 3 and BAL.match(f[2]) and len(accs) < MAXU:
            accs.append([f[0], f[1], int(f[2])])
    return accs


def respond(accs, line):
    """Trả (phản hồi hoặc None nếu bỏ qua, dừng?)."""
    t = [x for x in line.split(" ") if x]
    if not t:
        return None, False
    c = t[0]
    find = lambda u: next((i for i, a in enumerate(accs) if a[0] == u), -1)  # noqa: E731
    if c == "GET":
        if len(t) != 2 or len(t[1]) > 31:
            return "ERR SYNTAX", False
        i = find(t[1])
        return ("ERR NOUSER" if i < 0 else "OK %s %d" % (accs[i][1], accs[i][2])), False
    if c == "ADD":
        if len(t) != 4 or len(t[1]) > 31 or len(t[2]) > 31 or not BAL.match(t[3]):
            return "ERR SYNTAX", False
        if find(t[1]) >= 0:
            return "ERR EXISTS", False
        if len(accs) >= MAXU:
            return "ERR FULL", False
        accs.append([t[1], t[2], int(t[3])])
        return "OK", False
    if c == "SET":
        if len(t) != 3 or len(t[1]) > 31 or not BAL.match(t[2]):
            return "ERR SYNTAX", False
        i = find(t[1])
        if i < 0:
            return "ERR NOUSER", False
        accs[i][2] = int(t[2])
        return "OK", False
    if c == "DEL":
        if len(t) != 2 or len(t[1]) > 31:
            return "ERR SYNTAX", False
        i = find(t[1])
        if i < 0:
            return "ERR NOUSER", False
        del accs[i]
        return "OK", False
    if c == "QUIT":
        if len(t) != 1:
            return "ERR SYNTAX", False
        return "BYE", True
    return "ERR UNKNOWN", False


class Sim(iosim.Sim):
    def command(self, line, f, quiet):
        if f[0] != "RUN":
            raise ValueError(line)
        path, cmdf = f[1], f[2]
        accs = load(self.files[path]) if path in self.files else []
        for ln in self.files[cmdf].decode("latin-1").split("\n"):
            ln = ln.rstrip("\r")
            r, stop = respond(accs, ln)
            if r is not None and not quiet:
                self.emit(r)
            if stop:
                break
        if not self.can_create(path):
            ret = -1
        else:
            self.create(path, "".join("%s %s %d\n" % tuple(a) for a in accs).encode())
            ret = len(accs)
        if not quiet:
            self.emit("ret=%d" % ret)
        return ret


def expected(data):
    return Sim().run(data)


def W(name, data):
    return "W %s %s\n" % (name, iosim.hexs(data if isinstance(data, bytes) else data.encode()))


def db_text(accs):
    return "".join("%s %s %d\n" % a for a in accs)


def run(db, cmds, eol="\n"):
    text = "".join(c + eol for c in cmds)
    return W("cmds.in", text) + "RUN %s cmds.in\nCAT %s\n" % (db, db)


def rname(rng, n=None):
    return "".join(rng.choice("abcdefghijklmnopqrstuvwxyz0123456789_") for _ in range(n or rng.randint(1, 10)))


def generate(rng):
    T = []
    base = [("admin", "secret", 1000), ("guest", "nopass", 50), ("sv20201234", "matkhau123", 0)]
    T.append(("basic_example", W("accounts.txt", db_text(base[:2])) + run("accounts.txt", [
        "GET guest", "ADD sv1 pw 7", "ADD sv1 pw 8", "DEL admin", "SET guest 99", "LOGIN x", "QUIT"])))
    T.append(("basic_get", W("accounts.txt", db_text(base)) + run("accounts.txt", ["GET admin", "GET guest", "GET sv20201234", "GET nobody"])))
    T.append(("basic_add_appends_at_end", W("accounts.txt", db_text(base)) + run("accounts.txt", ["ADD u1 p1 5", "ADD u2 p2 -6", "GET u2"])))
    T.append(("basic_set_and_del", W("accounts.txt", db_text(base)) + run("accounts.txt", ["SET admin 5", "SET nobody 5", "DEL guest", "DEL nobody", "GET guest"])))
    T.append(("basic_quit_stops", W("accounts.txt", db_text(base)) + run("accounts.txt", ["ADD a b 1", "QUIT", "ADD c d 2", "DEL admin"])))
    T.append(("basic_eof_without_quit_saves", W("accounts.txt", db_text(base)) + run("accounts.txt", ["DEL admin", "ADD z z 9"])))
    T.append(("basic_crlf_commands", W("accounts.txt", db_text(base)) + run("accounts.txt", ["GET admin", "ADD a b 1", "DEL guest", "QUIT"], eol="\r\n")))
    T.append(("basic_crlf_in_db_file", W("accounts.txt", "admin secret 1000\r\nguest nopass 50\r\n") + run("accounts.txt", ["GET guest", "SET admin 7"])))
    T.append(("edge_db_missing_is_empty", run("nofile.txt", ["GET a", "ADD a b 1", "GET a"])))
    T.append(("edge_db_empty_file", W("accounts.txt", b"") + run("accounts.txt", ["GET a", "ADD x y 3"])))
    T.append(("edge_no_commands_rewrites", W("accounts.txt", db_text(base)) + run("accounts.txt", [])))
    T.append(("edge_db_unterminated_last_line", W("accounts.txt", "admin secret 1000\nguest nopass 50") + run("accounts.txt", ["GET guest", "ADD n p 1"])))
    T.append(("edge_db_blank_and_bad_lines_dropped", W("accounts.txt", "admin secret 1000\n\nbad line\nonly two\nx y notnum\nguest nopass 50 extra\nok pw -5\n   \n") + run("accounts.txt", ["GET admin", "GET ok", "GET guest"])))
    T.append(("edge_db_extra_spaces", W("accounts.txt", "  admin    secret   1000  \nguest\tnopass\t50\n") + run("accounts.txt", ["GET admin", "GET guest"])))
    T.append(("edge_commands_blank_lines_ignored", W("accounts.txt", db_text(base)) + run("accounts.txt", ["", "GET admin", "", "   ", "DEL guest", ""])))
    T.append(("edge_commands_extra_spaces", W("accounts.txt", db_text(base)) + run("accounts.txt", ["GET    admin", "ADD   a   b   5", "SET  admin   7", "DEL   guest"])))
    T.append(("edge_commands_empty_file", W("accounts.txt", db_text(base)) + W("cmds.in", b"") + "RUN accounts.txt cmds.in\nCAT accounts.txt\n"))
    T.append(("edge_last_command_no_newline", W("accounts.txt", db_text(base)) + W("cmds.in", b"GET admin\nDEL guest") + "RUN accounts.txt cmds.in\nCAT accounts.txt\n"))
    T.append(("edge_quit_last_no_newline", W("accounts.txt", db_text(base)) + W("cmds.in", b"DEL guest\nQUIT") + "RUN accounts.txt cmds.in\nCAT accounts.txt\n"))
    T.append(("edge_syntax_errors", W("accounts.txt", db_text(base)) + run("accounts.txt", [
        "GET", "GET a b", "ADD", "ADD a", "ADD a b", "ADD a b 1 2", "SET", "SET admin", "SET admin 1 2", "DEL", "DEL a b", "QUIT now"])))
    T.append(("edge_balance_invalid_forms", W("accounts.txt", db_text(base)) + run("accounts.txt", [
        "ADD a b 12abc", "ADD a b 1.5", "ADD a b +5", "ADD a b -", "ADD a b --5", "ADD a b 0x10", "ADD a b 1e3", "SET admin 12abc", "SET admin x", "SET admin 5.0", "GET admin", "GET a"])))
    T.append(("edge_balance_valid_forms", W("accounts.txt", db_text(base)) + run("accounts.txt", [
        "ADD a b 0", "ADD c d -0", "ADD e f 007", "ADD g h -5", "SET admin -9", "SET guest 000", "GET a", "GET c", "GET e", "GET g", "GET admin", "GET guest"])))
    T.append(("edge_balance_64bit", W("accounts.txt", db_text(base)) + run("accounts.txt", [
        "ADD big x 1000000000000", "ADD huge y 1099511627776", "ADD neg z -999999999999999", "SET admin 4294967296", "SET guest 2147483648",
        "GET big", "GET huge", "GET neg", "GET admin", "GET guest"])))
    T.append(("edge_name_lengths", W("accounts.txt", db_text(base)) + run("accounts.txt", [
        "ADD %s p 1" % ("u" * 31), "ADD %s p 1" % ("u" * 32), "ADD u %s 1" % ("p" * 31), "ADD u2 %s 1" % ("p" * 32), "GET %s" % ("u" * 31), "GET %s" % ("u" * 32),
        "SET %s 5" % ("u" * 32), "DEL %s" % ("u" * 32), "GET admin"])))
    T.append(("edge_unknown_commands", W("accounts.txt", db_text(base)) + run("accounts.txt", [
        "get admin", "Get admin", "LOGIN a b", "HELP", "ADDX a b 1", "GETADMIN", "QUITX", "quit", "?", "123"])))
    T.append(("edge_del_first_middle_last", W("accounts.txt", db_text([("a%d" % i, "p", i) for i in range(7)])) + run("accounts.txt", ["DEL a0", "DEL a3", "DEL a6", "ADD z p 9"])))
    T.append(("edge_del_all_then_add", W("accounts.txt", db_text(base)) + run("accounts.txt", ["DEL admin", "DEL guest", "DEL sv20201234", "GET admin", "ADD x y 1"])))
    T.append(("edge_del_all_ends_empty_file", W("accounts.txt", db_text(base)) + run("accounts.txt", ["DEL admin", "DEL guest", "DEL sv20201234"])))
    T.append(("edge_add_after_del_same_user", W("accounts.txt", db_text(base)) + run("accounts.txt", ["DEL admin", "ADD admin new 1", "GET admin"])))
    # đủ 1000
    full = [("u%04d" % i, "p", i) for i in range(1000)]
    T.append(("edge_full_1000_add_rejected", W("accounts.txt", db_text(full)) + run("accounts.txt", ["ADD extra x 1", "GET u0999", "ADD u0005 x 1", "DEL u0500", "ADD extra x 1", "ADD more x 1"])))
    T.append(("edge_999_then_add_to_1000", W("accounts.txt", db_text(full[:999])) + run("accounts.txt", ["ADD last x 1", "ADD over x 1", "GET last"])))
    T.append(("edge_file_has_1001_lines", W("accounts.txt", db_text(full + [("u1000", "p", 1000)])) + run("accounts.txt", ["GET u0999", "GET u1000"])))
    # đường dẫn không ghi được
    T.append(("edge_unwritable_db_path", "W cmds.in " + iosim.hexs(b"ADD a b 1\nGET a\n") + "\nRUN nodir/acc.txt cmds.in\nEXISTS nodir/acc.txt\n"))
    # rò fd
    T.append(("robust_repeat_300_runs", W("accounts.txt", db_text(base)) + W("cmds.in", b"GET admin\nSET guest 5\n") + "REPEAT 300 RUN accounts.txt cmds.in\nRUN accounts.txt cmds.in\nCAT accounts.txt\n"))
    T.append(("robust_repeat_300_missing_db", W("cmds.in", b"GET admin\n") + "REPEAT 300 RUN nofile.txt cmds.in\nCAT nofile.txt\n"))
    T.append(("robust_repeat_300_unwritable", W("cmds.in", b"ADD a b 1\n") + "REPEAT 300 RUN nodir/acc.txt cmds.in\n"))
    T.append(("robust_flush_visible_immediately", W("accounts.txt", db_text(base)) + run("accounts.txt", ["ADD n p 1"]) + run("accounts.txt", ["DEL admin"])))
    # ngẫu nhiên so với mô hình
    for k in range(5):
        users = [rname(rng) for _ in range(rng.randint(2, 12))]
        db0 = [(u, rname(rng), rng.randint(-1000, 10 ** 12)) for u in dict.fromkeys(users)]
        cmds = []
        for _ in range(rng.randint(30, 120)):
            u = rng.choice(users + [rname(rng)])
            kind = rng.randrange(9)
            if kind == 0:
                cmds.append("GET " + u)
            elif kind == 1:
                cmds.append("ADD %s %s %d" % (u, rname(rng), rng.randint(-5, 10 ** 13)))
            elif kind == 2:
                cmds.append("SET %s %d" % (u, rng.randint(-5, 10 ** 13)))
            elif kind == 3:
                cmds.append("DEL " + u)
            elif kind == 4:
                cmds.append(rng.choice(["", "GET", "ADD x", "SET a b c", "DEL", "FOO bar", "GET a b", "ADD a b c"]))
            elif kind == 5:
                cmds.append("SET %s %s" % (u, rng.choice(["x1", "1x", "1.5", "-", "+3"])))
            else:
                cmds.append(rng.choice(["GET ", "ADD ", u]) + (" " if rng.random() < 0.3 else ""))
        if rng.random() < 0.5:
            cmds.append("QUIT")
        T.append((f"robust_random_{k}", W("accounts.txt", db_text(db0)) + run("accounts.txt", cmds)))
    # nhiều lệnh
    users = ["u%03d" % i for i in range(300)]
    db0 = [(u, "p", i) for i, u in enumerate(users)]
    cmds = []
    for _ in range(2500):
        u = rng.choice(users)
        k = rng.randrange(5)
        cmds.append(["GET " + u, "SET %s %d" % (u, rng.randint(0, 99)), "DEL " + u, "ADD %s q %d" % (u, rng.randint(0, 9)), "GET " + u][k])
    T.append(("stress_2500_commands", W("accounts.txt", db_text(db0)) + run("accounts.txt", cmds)))
    return T
