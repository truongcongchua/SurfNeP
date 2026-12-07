"""Sinh test cho io-sprintf-fprintf-file. Chạy: python judge/judge.py gentests problems/io-sprintf-fprintf-file
Oracle độc lập: dựng bản ghi bằng toán tử % của Python rồi cộng độ dài."""

CH = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 %._-|:;,"


def expected(data):
    text = data.decode("latin-1")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    out, recs, returned = [], [], 0
    for i, ln in enumerate(lines, 1):
        ln = ln.split("\r")[0]
        rec = "%03d|%s\n" % (i, ln)
        recs.append(rec)
        returned += len(rec)
        out.append("%d: fprintf=%d sprintf=%d\n" % (i, len(rec), len(rec)))
    body = "".join(recs)
    out.append("a.txt=%d b.txt=%d returned=%d same=yes\n" % (len(body), len(body), returned))
    out.append("--- a.txt ---\n")
    out.append(body)
    return "".join(out)


def rl(rng, n):
    return "".join(rng.choice(CH) for _ in range(n))


def generate(rng):
    T = []
    T.append(("basic_four_lines", "hello\n50% off\n\nx\n"))
    T.append(("basic_plain_words", "alpha\nbeta\ngamma\n"))
    T.append(("basic_with_spaces", "two words\n  leading spaces\ntrailing spaces  \n"))
    T.append(("edge_empty_input", ""))
    T.append(("edge_single_empty_line", "\n"))
    T.append(("edge_only_blank_lines", "\n\n\n\n"))
    T.append(("edge_one_line", "only one\n"))
    for n in (1, 59, 60):
        T.append((f"edge_line_len_{n}", ("L" * n) + "\nshort\n"))
    T.append(("edge_percent_directives", "%s\n%d\n%n\n%x%x%x%x\n%5.2f%%\n%\n%%\n%s%s%s%s%s%s%s%s\n"))
    T.append(("edge_pipe_and_digits", "|||\n001|x\n999|y\n"))
    T.append(("edge_index_passes_999", "".join(f"r{k}\n" for k in range(1, 1003))))
    T.append(("edge_index_passes_9999", "".join("z\n" for _ in range(10003))))
    T.append(("stream_crlf", "hello\r\n50% off\r\n\r\nx\r\n"))
    T.append(("stream_no_final_newline", "first\nlast without newline"))
    T.append(("stream_no_final_newline_empty_last", "first\n\n"))
    T.append(("robust_random_300", "".join(rl(rng, rng.randint(0, 60)) + "\n" for _ in range(300))))
    T.append(("robust_lines_len_58_to_60", "".join(rl(rng, rng.choice([58, 59, 60])) + "\n" for _ in range(80))))
    T.append(("robust_all_percent", "".join(rl(rng, rng.randint(1, 20)).replace("a", "%s").replace("b", "%n") + "\n" for _ in range(80))))
    T.append(("stress_20000_lines", "".join(rl(rng, rng.randint(0, 60)) + "\n" for _ in range(20000))))
    T.append(("stress_100000_short_lines", "".join(rl(rng, rng.randint(0, 6)) + "\n" for _ in range(100000))))
    return T
