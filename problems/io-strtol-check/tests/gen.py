"""Sinh test cho io-strtol-check. Chạy: python judge/judge.py gentests problems/io-strtol-check
Oracle độc lập: biểu thức chính quy + int() của Python."""
import re

R = re.compile(r"^[+-]?[0-9]+$")


def one(tok):
    if R.match(tok):
        v = int(tok)
        if -2147483648 <= v <= 2147483647:
            return "INT %d" % v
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

    add("basic_valid", ["0", "1", "42", "-17", "+5", "007", "123456789"])
    add("basic_trailing_garbage", ["12abc", "5 ", "7.5", "3,4", "1e3", "9-9", "5\t", "0 0"])
    add("basic_not_numbers", ["abc", "x1", "--5", "+-5", "-+5", "++5", "-", "+", ".", "0x1F", "0b11", "1_000", "٣"])
    add("edge_blank", ["", "", "\t", " "])
    add("edge_leading_space", [" 5", "  5", "\t5", "\v5", "\f5", " -5", " +5", " "])
    add("edge_int_bounds", ["2147483647", "2147483648", "2147483649", "-2147483648", "-2147483649", "+2147483647", "+2147483648",
                            "4294967295", "4294967296", "4294967297", "-4294967296"])
    add("edge_64bit_bounds", ["9223372036854775807", "9223372036854775808", "-9223372036854775808", "-9223372036854775809",
                              "18446744073709551615", "18446744073709551616", "99999999999999999999999"])
    add("edge_leading_zeros", ["0" * 100 + "5", "-" + "0" * 50 + "7", "0" * 190, "+" + "0" * 30 + "2147483647", "0" * 30 + "2147483648"])
    add("edge_long_digits_big", ["9" * 100, "-" + "9" * 100, "1" + "0" * 150, "5" * 199])
    add("edge_zero_forms", ["0", "-0", "+0", "00", "-00", "+00"])
    add("edge_octal_hex_lookalikes", ["010", "0x10", "0X10", "0b1", "0o7", "08", "09", "0x", "0xg"])
    add("edge_sign_only_and_signs", ["+1", "-1", "+", "-", "+ 1", "- 1", "1+", "1-"])
    add("edge_digits_then_space_then_digits", ["1 2", "12 34", "1  ", "  1"])
    T.append(("stream_crlf", "5\r\n-3\r\nabc\r\n\r\n99999999999\r\n"))
    T.append(("stream_no_final_newline", "5\n7"))
    T.append(("edge_empty_input", ""))
    T.append(("edge_only_newline", "\n"))
    toks = []
    for _ in range(400):
        k = rng.randrange(6)
        if k == 0:
            toks.append(str(rng.randint(-2 ** 31 - 3, 2 ** 31 + 3)))
        elif k == 1:
            toks.append(str(rng.randint(-10 ** 12, 10 ** 12)))
        elif k == 2:
            toks.append(rng.choice(["", " ", "+", "-"]) + "".join(rng.choice("0123456789") for _ in range(rng.randint(0, 12))))
        elif k == 3:
            toks.append("".join(rng.choice("0123456789+- .x") for _ in range(rng.randint(1, 6))))
        elif k == 4:
            toks.append(str(rng.randint(-100, 100)) + rng.choice(["a", " ", "z9", ""]))
        else:
            toks.append(rng.choice(["", " "]) + str(rng.randint(0, 99999)))
    add("robust_random_400", toks)
    add("stress_30000_tokens", [str(rng.randint(-2 ** 31 - 5, 2 ** 31 + 5)) if rng.random() < 0.8 else rng.choice(["x", "1x", " 1", ""])
                                for _ in range(30000)])
    return T
