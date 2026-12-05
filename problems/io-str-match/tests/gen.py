"""Sinh test cho io-str-match. Chạy: python judge/judge.py gentests problems/io-str-match
Oracle độc lập: dùng str.find / in / startswith / count của Python."""
T = ["apple", "banana", "grape", "apple pie", "pineapple", "cherry"]


def respond(line):
    if line == "QUIT":
        return "BYE"
    if line == "LIST":
        return "ITEMS " + ",".join(T)
    if line.startswith("GET ") and len(line) > 4:
        s = line[4:]
        return "FOUND %d" % T.index(s) if s in T else "MISSING"
    if line.startswith("FIND ") and len(line) > 5:
        s = line[5:]
        hits = [i for i, t in enumerate(T) if s in t]
        return "MATCH " + " ".join(map(str, hits)) if hits else "NOMATCH"
    if line.startswith("EXT ") and len(line) > 4:
        s = line[4:]
        i = s.rfind(".")
        return "EXT " + s[i + 1:] if i >= 0 and i + 1 < len(s) else "NOEXT"
    if line.startswith("HOST ") and len(line) > 5:
        s = line[5:]
        if s.count("@") == 1 and not s.startswith("@") and not s.endswith("@"):
            u, h = s.split("@")
            return "USER %s HOST %s" % (u, h)
        return "BAD"
    return "UNKNOWN"


def expected(data):
    out = []
    lines = data.decode("latin-1").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    for l in lines:
        l = l[:-1] if l.endswith("\r") else l
        out.append(respond(l))
        if l == "QUIT":
            break
    return "".join(o + "\n" for o in out)


def generate(rng):
    T_ = []

    def add(name, lines, eol="\n"):
        T_.append((name, "".join(l + eol for l in lines)))

    add("basic_get", ["GET apple", "GET banana", "GET grape", "GET apple pie", "GET pineapple", "GET cherry", "GET kiwi"])
    add("basic_find", ["FIND apple", "FIND pie", "FIND an", "FIND e", "FIND zzz", "FIND cherry"])
    add("basic_ext", ["EXT a.txt", "EXT archive.tar.gz", "EXT noext", "EXT a.", "EXT .bashrc", "EXT x.y.z.w"])
    add("basic_host", ["HOST an@hust.edu.vn", "HOST a@b", "HOST x@", "HOST @y", "HOST a@@b", "HOST a@b@c", "HOST none"])
    add("basic_list_quit", ["LIST", "QUIT", "LIST"])
    add("edge_quit_variants", ["QUIT now", "QUITX", "quit", "Quit", " QUIT", "QUIT ", "QUIT\t", "QUI", "QUITQUIT", "QUIT"])
    add("edge_list_variants", ["LISTX", "LIST ", "list", " LIST", "LIS", "LIST LIST", "LIST"])
    add("edge_get_prefix_traps", ["GETX apple", "GETAWAY", "GET", "GET ", "GET  apple", "get apple", " GET apple", "GET apple ", "GET Apple"])
    add("edge_get_exact_match_only", ["GET app", "GET apple p", "GET apple pi", "GET pie", "GET pine", "GET e", "GET apple pie ", "GET applepie"])
    add("edge_get_arg_with_spaces", ["GET apple pie", "GET a b", "GET   "])
    add("edge_find_substring_positions", ["FIND a", "FIND p", "FIND pp", "FIND ple", "FIND le p", "FIND pie", "FIND ine", "FIND rr", "FIND y"])
    add("edge_find_prefix_vs_infix", ["FIND apple", "FIND pine", "FIND pineapple", "FIND apple pie", "FIND pple", "FIND grap", "FIND rape"])
    add("edge_find_empty_arg", ["FIND", "FIND ", "FINDapple", "FIND  "])
    add("edge_find_case", ["FIND Apple", "FIND APPLE", "FIND aPPle"])
    add("edge_find_whole_table", ["FIND a", "FIND e", "FIND r"])
    add("edge_ext_dots", ["EXT ..", "EXT a..b", "EXT .", "EXT a.b.", "EXT .a", "EXT a.b.c.d.e", "EXT file.TXT", "EXT x. y"])
    add("edge_ext_empty_arg", ["EXT", "EXT ", "EXTa.b"])
    add("edge_host_at_positions", ["HOST @", "HOST @@", "HOST a@", "HOST @a", "HOST a@b", "HOST ab@cd", "HOST a@b@", "HOST @a@b", "HOST a b@c d"])
    add("edge_host_empty_arg", ["HOST", "HOST ", "HOSTa@b"])
    add("edge_blank_and_unknown", ["", " ", "HELLO", "?", "get", "FIND", "123", "GET\tapple"])
    add("edge_quit_stops_reading", ["GET apple", "QUIT", "GET banana", "LIST", "garbage"])
    add("edge_quit_first", ["QUIT", "LIST"])
    add("stream_crlf", ["GET apple", "FIND pie", "EXT a.b", "HOST a@b", "LIST", "QUIT", "LIST"], eol="\r\n")
    T_.append(("stream_no_final_newline", "GET apple\nQUIT"))
    T_.append(("edge_empty_input", ""))
    T_.append(("edge_no_quit_just_ends", "GET apple\nLIST\n"))
    pool = []
    for _ in range(500):
        k = rng.randrange(8)
        if k == 0:
            pool.append("GET " + rng.choice(T + ["app", "pie", "x", "apple pie ", "Apple"]))
        elif k == 1:
            pool.append("FIND " + "".join(rng.choice("aeplrnich ") for _ in range(rng.randint(0, 4))))
        elif k == 2:
            pool.append("EXT " + "".join(rng.choice("ab.") for _ in range(rng.randint(0, 6))))
        elif k == 3:
            pool.append("HOST " + "".join(rng.choice("ab@") for _ in range(rng.randint(0, 6))))
        elif k == 4:
            pool.append(rng.choice(["LIST", "LISTX", "LIST ", "list"]))
        elif k == 5:
            pool.append(rng.choice(["QUIT x", "QUITT", "quit", "Q"]))
        elif k == 6:
            pool.append(rng.choice(["GET", "FIND", "EXT", "HOST", "GET ", "FIND ", "EXT ", "HOST "]))
        else:
            pool.append("".join(rng.choice("abGETFIND @.") for _ in range(rng.randint(0, 8))))
    add("robust_random_500", pool)
    add("stress_30000_lines", [rng.choice(["GET apple", "FIND pie", "EXT a.b.c", "HOST a@b", "LIST", "nope", "FIND e"]) for _ in range(30000)])
    return T_
