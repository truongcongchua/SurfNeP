"""Sinh test cho io-strtod-check. Chạy: python judge/judge.py gentests problems/io-strtod-check
Oracle độc lập: biểu thức chính quy + float() của Python, in bằng %.6g (cùng quy tắc với printf)."""
import re

R = re.compile(r"([+-]?)(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
INF = float("inf")


def one(tok):
    if R.fullmatch(tok):
        v = float(tok)
        if v != INF and v != -INF:
            return "NUM %.6g" % v
    return "BAD"


def expected(data):
    lines = data.decode("latin-1").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return "".join(one(l[:-1] if l.endswith("\r") else l) + "\n" for l in lines)


def generate(rng):
    T = []

    def add(name, toks, eol="\n"):
        T.append((name, "".join(t + eol for t in toks)))

    add("basic_valid", ["3.14", "-0.5", "1e3", ".5", "1.", "0", "42", "+7.25", "1E-3", "123456.789"])
    add("basic_not_numbers", ["abc", "x1.5", "--5", "+-5", "-+5", ".", "+.", "-.", "-", "+", "e5", ".e5", "1.2.3", "1,5"])
    add("basic_trailing_garbage", ["1.5x", "2e3z", "7 ", "3.5\t", "1e", "1e+", "1e-", "1.5e3.5", "1e5e5", "9-9", "0 0"])
    add("edge_blank", ["", "", "\t", " "])
    add("edge_leading_space", [" 2.5", "  2.5", "\t2.5", "\v2.5", "\f2.5", " -2.5", " +2.5", " "])
    add("edge_hex", ["0x10", "0X1F", "0x1p3", "0x.8", "-0x10", "0xg", "0x", "0xABC"])
    add("edge_inf_nan", ["inf", "-inf", "+inf", "INF", "Infinity", "infinity", "nan", "NaN", "-nan", "nan(0x1)", "NAN"])
    add("edge_negative_zero", ["-0", "-0.0", "+0", "0.0", "-0e5", "0e0", "-.0"])
    add("edge_overflow", ["1e308", "1.7976931348623157e308", "1.7976931348623159e308", "1.8e308", "1e309", "-1e309",
                          "1e400", "-1e400", "9e999999999999999999", "1" + "0" * 199])
    add("edge_underflow", ["1e-310", "4.9e-324", "2e-324", "1e-330", "1e-400", "-1e-400", "1e-99999999999999999999",
                           "2.2250738585072014e-308", "2.2250738585072011e-308"])
    add("edge_exponent_forms", ["1e0", "1e+0", "1e-0", "1E5", "1e05", "1e+05", "1.e5", ".5e1", "1e-5", "5e3", "5E+3"])
    add("edge_long_mantissa", ["9" * 199, "1" * 199 + ".", "0." + "0" * 150 + "1", "-" + "7" * 100 + "." + "3" * 90,
                               "0" * 190 + "5", "1" + "0" * 100 + "e-100", "123456789012345678901234567890.123456789"])
    add("edge_rounding_to_6_digits", ["0.1", "0.2", "0.3", "1234567", "123456.7", "0.000123456789", "999999.5", "9999995", "1e5", "1e6",
                                      "1e-4", "1e-5", "100000", "1000000", "2.5e-5", "123456789"])
    add("edge_integers_as_reals", ["0", "1", "-1", "007", "-007", "2147483648", "9223372036854775808", "18446744073709551616"])
    add("edge_sign_misuse", ["+1", "-1", "1+", "1-", "+ 1", "- 1", "1e+ 5", "1 e5", "1e 5", "++1.5", "1.5-"])
    T.append(("stream_crlf", "3.14\r\n-2\r\nabc\r\n\r\n1e400\r\n"))
    T.append(("stream_no_final_newline", "1.5\n2.5"))
    T.append(("edge_empty_input", ""))
    T.append(("edge_only_newline", "\n"))

    def real():
        k = rng.randrange(6)
        v = rng.uniform(-1, 1) * 10 ** rng.randint(-12, 12)
        if k == 0:
            return "%.17g" % v
        if k == 1:
            return "%e" % v
        if k == 2:
            return "%.3f" % v
        if k == 3:
            return repr(v)
        if k == 4:
            return "%g" % v
        return str(rng.randint(-10 ** 9, 10 ** 9))

    toks = []
    for _ in range(400):
        k = rng.randrange(6)
        if k <= 1:
            toks.append(real())
        elif k == 2:
            toks.append("".join(rng.choice("0123456789+-.eE x") for _ in range(rng.randint(1, 8))))
        elif k == 3:
            toks.append(real() + rng.choice(["a", " ", "z9", "e", ".", "-", ""]))
        elif k == 4:
            toks.append(rng.choice(["", " ", "+", "-"]) + "".join(rng.choice("0123456789.") for _ in range(rng.randint(0, 10))))
        else:
            toks.append(rng.choice(["1e", "-2.5e", "3E", ".5E"]) + str(rng.randint(-400, 400)))
    add("robust_random_400", toks)
    add("robust_exponent_sweep", ["1e%d" % e for e in range(-340, 340, 3)] + ["-9.99e%d" % e for e in range(-340, 340, 7)])
    add("stress_30000_tokens", [real() if rng.random() < 0.8 else rng.choice(["x", "1x", " 1", "", "1e", "nan", "0x1"])
                                for _ in range(30000)])
    return T
