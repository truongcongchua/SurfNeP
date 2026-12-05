"""Sinh test cho io-printf-format. Chạy: python judge/judge.py gentests problems/io-printf-format
Oracle độc lập: định dạng bằng toán tử % của Python (cùng quy tắc với printf)."""

NAME_CH = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789%._-"


def expected(data):
    out = ["%-10s|%5s|%8s" % ("Name", "Qty", "Amount")]
    tq, total = 0, 0.0
    for ln in data.decode("latin-1").split("\n"):
        f = ln.split()
        if len(f) != 3:
            continue
        name, q, p = f[0], int(f[1]), float(f[2])
        shown = name[:7] + "..." if len(name) > 10 else name
        amt = q * p
        out.append("%-10s|%5d|%8.2f" % (shown, q, amt))
        tq += q
        total += amt
    out.append("%-10s|%5d|%8.2f" % ("TOTAL", tq, total))
    return "\n".join(out) + "\n"


def nm(rng, n):
    return "".join(rng.choice(NAME_CH) for _ in range(n))


def price(rng):
    return rng.choice([f"{rng.randint(-999, 999)}.{rng.randint(0, 999):03d}", str(rng.randint(-50, 500)),
                       f"{rng.randint(0, 99)}.{rng.randint(0, 9)}"])


def generate(rng):
    T = []
    T.append(("basic_three_rows", "apple 3 1.5\nwatermelon_big 2 12.345\nx 10 0.005\n"))
    T.append(("basic_integers_only", "a 1 1\nb 2 2\nc 3 3\n"))
    T.append(("basic_blank_lines", "\na 1 1.25\n\n\nb 2 2.5\n"))
    T.append(("edge_no_rows", ""))
    T.append(("edge_one_row", "kem 7 3.333\n"))
    for n in (1, 9, 10, 11, 12, 20, 40):
        T.append((f"edge_name_len_{n}", f"{'n' * (n - 1)}q 2 1.5\n"))
    T.append(("edge_name_percent", "50%off 1 1\n%s%s%s%s 2 2\n%n%n 3 3\n%d%d%d%d%d%d 4 4\n%5.2f%% 5 5\n"))
    T.append(("edge_negative_qty", "a -5 2.5\nb -1 -1\nc 3 -0.5\n"))
    T.append(("edge_negative_zero", "a 0 -1.5\nb 0 -0.001\n"))
    T.append(("edge_rounding_half", "a 1 0.125\nb 1 0.375\nc 1 2.675\nd 1 1.005\ne 1 0.005\nf 1 0.015\n"))
    T.append(("edge_wide_numbers", "a 99999 999.999\nb -99999 999.999\nc 100 0.01\n"))
    T.append(("edge_amount_exactly_8_wide", "a 1 12345.67\nb 1 123456.78\nc 1 1234567.89\nd 1 -1234.56\n"))
    T.append(("edge_zero_price", "a 5 0\nb 5 0.0\nc 0 5\n"))
    T.append(("stream_crlf", "abc 1 1.5\r\nlongname_here_12 2 2.5\r\n"))
    T.append(("stream_no_final_newline", "abc 1 1.5\nxyz 2 2.5"))
    rows = []
    for _ in range(300):
        rows.append(f"{nm(rng, rng.randint(1, 40))} {rng.randint(-99999, 99999) // 100} {price(rng)}")
    T.append(("robust_random_300", "\n".join(rows) + "\n"))
    T.append(("robust_names_len_10_11_mixed", "".join(f"{nm(rng, rng.choice([9, 10, 11]))} {rng.randint(1, 9)} {price(rng)}\n" for _ in range(100))))
    T.append(("robust_percent_names", "".join(f"{nm(rng, rng.randint(1, 12)).replace('a', '%s').replace('b', '%d')} 1 1.5\n" for _ in range(80))))
    T.append(("stress_20000_rows", "".join(f"{nm(rng, rng.randint(1, 25))} {rng.randint(-999, 999)} {price(rng)}\n" for _ in range(20000))))
    return T
