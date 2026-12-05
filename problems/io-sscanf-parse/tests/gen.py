"""Sinh test cho io-sscanf-parse. Chạy: python judge/judge.py gentests problems/io-sscanf-parse
Oracle độc lập: kiểm tra bằng Python (tách trường bằng split + regex), không dùng cách sscanf."""
import re

NUM = re.compile(r"^[0-9]+(\.[0-9]+)?$")
NAME_CH = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789%.-_#"


def check(line):
    f = line.split()
    if len(f) != 3:
        return "ERR"
    a, name, c = f
    if not a.isdigit() or not (1 <= int(a) <= 99999999):
        return "ERR"
    if not 1 <= len(name) <= 19:
        return "ERR"
    if not NUM.match(c) or float(c) > 10:
        return "ERR"
    return "OK %s %.2f" % (name, float(c))


def expected(data):
    lines = data.decode("latin-1").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return "".join(check(l.rstrip("\r")) + "\n" for l in lines)


def nm(rng, n):
    return "".join(rng.choice(NAME_CH) for _ in range(n))


def generate(rng):
    T = []
    T.append(("basic_all_valid", "20201234 Nam 8.5\n20201235 Lan 9\n20201236 Hoa 7.25\n"))
    T.append(("basic_missing_field", "20201235 Lan\n20201236\nHoa\n"))
    T.append(("basic_extra_field", "1 Nam 7 thua\n1 Nam 7 8 9\n1 Nam 7 x\n"))
    T.append(("basic_spaces_around", "  5   Bao   10  \n\t7 Dung 3\n"))
    T.append(("basic_crlf", "11 An 5\r\n12 Binh\r\n13 Cuc 6.5 x\r\n"))
    T.append(("edge_blank_lines", "\n\n   \n1 A 1\n\n"))
    T.append(("edge_empty_input", ""))
    T.append(("edge_no_final_newline", "1 A 1\n2 B 2"))
    # mssv
    T.append(("edge_id_bounds", "1 A 5\n0 A 5\n-1 A 5\n99999999 A 5\n100000000 A 5\n123456789 A 5\n"))
    T.append(("edge_id_not_numeric", "12abc Nam 5\nabc Nam 5\n1.5 Nam 5\n12 3 5\n"))
    T.append(("edge_id_leading_zeros", "007 Bond 5\n00000001 A 5\n"))
    # tên
    for n in (1, 18, 19, 20, 21, 25, 40, 150):
        T.append((f"edge_name_len_{n}", f"1 {nm(rng, n)} 5\n2 {nm(rng, n)} 5.5\n"))
    T.append(("edge_name_with_percent", "1 50%off 5\n2 %s%s%s 6\n3 %n 7\n4 %d 8\n"))
    T.append(("edge_name_digits_only", "1 12345 5\n2 99999999999999999999 5\n"))
    # điểm
    T.append(("edge_score_bounds", "1 A 0\n1 A 10\n1 A 10.0\n1 A 10.00\n1 A 0.00\n1 A 10.01\n1 A 11\n1 A 100\n"))
    T.append(("edge_score_negative", "1 A -1\n1 A -0.5\n1 A -10\n"))
    T.append(("edge_score_rounding", "1 A 0.125\n1 A 0.126\n1 A 9.995\n1 A 7.005\n1 A 3.14159\n1 A 2.675\n"))
    T.append(("edge_score_not_numeric", "1 A abc\n1 A 5x\n1 A x5\n1 A 5,5\n"))
    T.append(("edge_score_integer_forms", "1 A 5\n1 A 05\n1 A 7.0\n1 A 7.00000\n"))
    # tổ hợp
    T.append(("stream_random_valid_300", "".join(
        f"{rng.randint(1, 99999999)} {nm(rng, rng.randint(1, 19))} {rng.choice([rng.randint(0, 10), round(rng.uniform(0, 10), rng.randint(1, 4))])}\n"
        for _ in range(300))))
    mix = []
    for _ in range(600):
        kind = rng.randrange(7)
        i, n, s = rng.randint(1, 99999999), nm(rng, rng.randint(1, 19)), round(rng.uniform(0, 10), 2)
        if kind == 0:
            mix.append(f"{i} {n} {s}")
        elif kind == 1:
            mix.append(f"{i} {n}")
        elif kind == 2:
            mix.append(f"{i} {n} {s} {nm(rng, 3)}")
        elif kind == 3:
            mix.append(f"{rng.randint(-5, 0)} {n} {s}")
        elif kind == 4:
            mix.append(f"{i} {nm(rng, rng.randint(20, 30))} {s}")
        elif kind == 5:
            mix.append(f"{i} {n} {rng.choice(['10.5', '11', '-0.1', '99'])}")
        else:
            mix.append("")
    T.append(("robust_mixed_600", "\n".join(mix) + "\n"))
    T.append(("robust_long_lines", "1 " + "x" * 190 + " 5\n" + "1 A 5 " + "y" * 190 + "\n" + " " * 190 + "\n"))
    T.append(("stress_50000_valid", "".join(f"{i % 99999999 + 1} N{i} {i % 11}.5\n" if i % 11 < 10 else f"{i} N{i} 10\n" for i in range(50000))))
    return T
