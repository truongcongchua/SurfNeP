"""Sinh test cho io-sscanf-fields. Chạy: python judge/judge.py gentests problems/io-sscanf-fields
Oracle độc lập: biểu thức chính quy của Python (không dùng cách sscanf)."""
import re

R_SEARCH = re.compile(r"^SEARCH ([^|]{1,15})\|([^|]{1,15})\|([^|]{1,15})$")
R_LOGIN = re.compile(r"^LOGIN user=([^ ]{1,31}) +pass=(.{1,63})$")
R_PRICE = re.compile(r"^PRICE +([0-9]+) +([0-9]+) *$")


def one(line):
    m = R_SEARCH.match(line)
    if m:
        return "SEARCH [%s] [%s] [%s]" % m.groups()
    m = R_LOGIN.match(line)
    if m:
        return "LOGIN [%s] [%s]" % m.groups()
    m = R_PRICE.match(line)
    if m:
        q, u = int(m.group(1)), int(m.group(2))
        if q <= 10 ** 9 and u <= 10 ** 9:
            return "PRICE total=%d" % (q * u)
    return "ERR"


def expected(data):
    lines = data.decode("latin-1").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return "".join(one(l[:-1] if l.endswith("\r") else l) + "\n" for l in lines)


def generate(rng):
    T = []

    def add(name, lines, eol="\n"):
        T.append((name, "".join(l + eol for l in lines)))

    add("basic_search_ok", ["SEARCH HAN|SGN|2026-12-20", "SEARCH DAD|HAN|2027-01-01", "SEARCH a|b|c"])
    add("basic_search_with_spaces", ["SEARCH Ha Noi|Sai Gon |20 Dec", "SEARCH  A| B |C ", "SEARCH | |  "])
    add("basic_login_ok", ["LOGIN user=an pass=abc", "LOGIN user=sv20201234 pass=mat khau 1", "LOGIN user=x   pass=y"])
    add("basic_price_ok", ["PRICE 1 1", "PRICE 1250000 3", "PRICE 0 0", "PRICE  7   8  ", "PRICE 1000000000 1000000000"])
    add("basic_unknown_commands", ["", "   ", "HELLO", "search A|B|C", "LOGIN", "QUIT", "PRICE", "SEARCH", " SEARCH A|B|C"])
    # SEARCH
    add("edge_search_empty_fields", ["SEARCH A||C", "SEARCH |B|C", "SEARCH A|B|", "SEARCH ||", "SEARCH |||"])
    add("edge_search_wrong_field_count", ["SEARCH A|B", "SEARCH A", "SEARCH A|B|C|D", "SEARCH A|B|C|", "SEARCH A|B|C||"])
    add("edge_search_field_len", ["SEARCH %s|B|C" % ("x" * n) for n in (14, 15, 16, 17)] + ["SEARCH A|%s|C" % ("y" * n) for n in (15, 16)]
        + ["SEARCH A|B|%s" % ("z" * n) for n in (15, 16, 30)])
    add("edge_search_prefix_variants", ["SEARCHA|B|C", "SEARCH  A|B|C", "SEARCH\tA|B|C", "SEARCH:A|B|C", "SEARCH"])
    add("edge_search_trailing_space_kept", ["SEARCH A|B|C ", "SEARCH A |B |C  ", "SEARCH  | | "])
    # LOGIN
    add("edge_login_missing_parts", ["LOGIN user=an", "LOGIN user=an pass=", "LOGIN user= pass=abc", "LOGIN user=an", "LOGIN pass=abc"])
    add("edge_login_blank_user", ["LOGIN user= x pass=y", "LOGIN user=  pass=y", "LOGIN user= pass=y"])
    add("edge_login_user_len", ["LOGIN user=%s pass=p" % ("u" * n) for n in (1, 30, 31, 32, 40)])
    add("edge_login_pass_len", ["LOGIN user=a pass=%s" % ("p" * n) for n in (1, 62, 63, 64, 100)])
    add("edge_login_pass_with_spaces", ["LOGIN user=a pass= x", "LOGIN user=a pass=x y  z", "LOGIN user=a pass=pass=1", "LOGIN user=a pass= ",
                                         "LOGIN user=a pass=b pass=c"])
    add("edge_login_glued", ["LOGIN user=anpass=x", "LOGIN user=an  pass=x", "LOGIN user=a pass=b", "LOGINuser=a pass=b", "LOGIN  user=a pass=b",
                             "LOGIN user=a passx"])
    # PRICE
    add("edge_price_bounds", ["PRICE 1000000000 1", "PRICE 1000000001 1", "PRICE 1 1000000001", "PRICE 1000000000 1000000001", "PRICE 0 1000000000"])
    add("edge_price_overflow_int", ["PRICE 100000 100000", "PRICE 65536 65536", "PRICE 999999999 999999999", "PRICE 1000000000 1000000000",
                                    "PRICE 2147483647 1", "PRICE 2147483648 1"])
    add("edge_price_bad_numbers", ["PRICE -5 6", "PRICE 5 -6", "PRICE 5x 6", "PRICE x 6", "PRICE 5.5 6", "PRICE 5 6.5", "PRICE 1e5 2", "PRICE 0x10 2"])
    add("edge_price_field_count", ["PRICE 5", "PRICE 5 6 7", "PRICE 5 6 x", "PRICE 5 6   ", "PRICE", "PRICE "])
    add("edge_price_leading_zeros", ["PRICE 007 008", "PRICE 000000000000000005 2", "PRICE 0000 0000"])
    add("edge_price_no_space", ["PRICE5 6", "PRICE\t5 6", "PRICE  5 6", "PRICES 5 6"])
    # luồng / CRLF
    add("stream_crlf", ["SEARCH A|B|C", "LOGIN user=u pass=p w", "PRICE 2 3", "BAD", ""], eol="\r\n")
    T.append(("stream_no_final_newline", "SEARCH A|B|C\nPRICE 2 3"))
    T.append(("edge_empty_input", ""))
    T.append(("edge_only_blank_lines", "\n\n\n"))
    # ngẫu nhiên
    pool = []
    for _ in range(500):
        k = rng.randrange(8)
        if k == 0:
            pool.append("SEARCH %s|%s|%s" % tuple("".join(rng.choice("AB c-1") for _ in range(rng.randint(0, 17))) for _ in range(3)))
        elif k == 1:
            pool.append("LOGIN user=%s pass=%s" % ("".join(rng.choice("ab1") for _ in range(rng.randint(0, 33))),
                                                 "".join(rng.choice("pq 1") for _ in range(rng.randint(0, 66)))))
        elif k == 2:
            pool.append("PRICE %d %d" % (rng.choice([0, 1, 12345, 10 ** 9, 10 ** 9 + 1, 99999]), rng.choice([0, 1, 777, 10 ** 9, 5])))
        elif k == 3:
            pool.append("PRICE %d" % rng.randint(0, 100))
        elif k == 4:
            pool.append(rng.choice(["SEARCH", "LOGIN", "PRICE", "X", "", "login user=a pass=b"]))
        elif k == 5:
            pool.append("SEARCH %s" % "|".join("x" * rng.randint(0, 3) for _ in range(rng.randint(1, 5))))
        elif k == 6:
            pool.append("LOGIN user=a%s pass=%s" % (rng.choice(["", " ", "  "]), rng.choice(["", "x", "y z"])))
        else:
            pool.append("PRICE %s %s" % (rng.choice(["5", "-5", "5a", "05"]), rng.choice(["6", "6 ", "6 7", "x"])))
    add("robust_random_500", pool)
    add("stress_20000_lines", [rng.choice(["SEARCH HAN|SGN|2026-12-20", "LOGIN user=sv1 pass=a b", "PRICE 123456 789", "nope", "PRICE 1 2 3"])
                               for _ in range(20000)])
    return T
