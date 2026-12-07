"""Sinh test cho io-sprintf-vs-fprintf. Chạy: python judge/judge.py gentests problems/io-sprintf-vs-fprintf
Oracle độc lập: định dạng bằng toán tử % của Python (cùng quy tắc làm tròn với printf)."""

NAME_CH = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789%._-"


def expected(data):
    out = []
    for ln in data.decode("latin-1").split("\n"):
        f = ln.split()
        if len(f) != 3:
            continue
        name, age, score = f[0], int(f[1]), float(f[2])
        body = "%s (%d) %.1f" % (name, age, score)
        out.append(body)
        out.append("sprintf=%d fprintf=%d buf=[%s]" % (len(body), len(body) + 1, body))
    return "".join(x + "\n" for x in out)


def nm(rng, n):
    return "".join(rng.choice(NAME_CH) for _ in range(n))


def score(rng):
    return rng.choice([f"{rng.randint(-99, 99)}.{rng.randint(0, 99):02d}", str(rng.randint(-50, 100)),
                       f"{rng.randint(0, 10)}.{rng.randint(0, 9)}"])


def generate(rng):
    T = []
    T.append(("basic_two_records", "An 20 8.5\nBinh 21 7.25\n"))
    T.append(("basic_integers", "x 1 1\ny 2 2\nz 3 3\n"))
    T.append(("basic_blank_lines", "\nAn 20 8.5\n\n\nBinh 21 7\n\n"))
    T.append(("edge_empty_input", ""))
    T.append(("edge_only_blank_lines", "\n\n\n"))
    T.append(("edge_one_record", "kem 7 3.333\n"))
    for n in (1, 2, 29, 30):
        T.append((f"edge_name_len_{n}", f"{'n' * n} 20 8.5\n"))
    T.append(("edge_negative_age", "a -5 2.5\nb -999 1\nc 999 0\n"))
    T.append(("edge_negative_score", "a 1 -0.5\nb 2 -10.25\nc 3 -0.04\n"))
    T.append(("edge_rounding", "a 1 0.25\nb 1 0.35\nc 1 2.45\nd 1 0.05\ne 1 99.95\nf 1 -0.05\n"))
    T.append(("edge_name_percent", "50%off 1 1\n%s%s%s%s 2 2\n%n%n 3 3\n%d%d%d%d%d%d 4 4\n%5.2f%% 5 5\n"))
    T.append(("edge_wide_numbers", "a 999 99999.99\nb -999 -99999.99\nc 0 0.00\n"))
    T.append(("edge_digit_count_changes", "a 9 9.9\nb 10 10.0\nc 99 99.9\nd 100 100.0\n"))
    T.append(("stream_crlf", "abc 1 1.5\r\nxyz 2 2.5\r\n"))
    T.append(("stream_no_final_newline", "abc 1 1.5\nxyz 2 2.5"))
    T.append(("robust_random_300", "".join(
        f"{nm(rng, rng.randint(1, 30))} {rng.randint(-999, 999)} {score(rng)}\n" for _ in range(300))))
    T.append(("robust_percent_names", "".join(
        f"{nm(rng, rng.randint(1, 10)).replace('a', '%s').replace('b', '%d').replace('c', '%n')} 1 1.5\n"
        for _ in range(80))))
    T.append(("robust_name_len_28_to_30", "".join(
        f"{nm(rng, rng.choice([28, 29, 30]))} {rng.randint(-999, 999)} {score(rng)}\n" for _ in range(60))))
    T.append(("stress_20000_rows", "".join(
        f"{nm(rng, rng.randint(1, 30))} {rng.randint(-999, 999)} {score(rng)}\n" for _ in range(20000))))
    return T
