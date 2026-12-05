"""Sinh test cho io-fgets-lines. Chạy: python judge/judge.py gentests problems/io-fgets-lines
Oracle độc lập: tách theo b"\\n" bằng Python."""
ALPHA = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 \t.,;:-_/()[]"


def expected(data):
    parts = data.split(b"\n")
    if parts and parts[-1] == b"":
        parts.pop()
    return "".join(f"{i} {len(p)}: {p.decode('latin-1')}\n" for i, p in enumerate(parts, 1))


def line(rng, n):
    return "".join(rng.choice(ALPHA) for _ in range(n))


def generate(rng):
    T = []
    T.append(("basic_three_lines", "alpha\nbeta\ngamma\n"))
    T.append(("basic_spaces_inside", "  hai  dau cach\n\ttab dau dong\ncuoi  \n"))
    T.append(("basic_numbers_and_symbols", "123 456\n[a,b;c]\n-_-\n"))
    T.append(("basic_random_short_30", "".join(line(rng, rng.randint(1, 20)) + "\n" for _ in range(30))))
    # biên của bộ đệm: 998..1000 ký tự (vừa đủ chỗ cho \n và \0 của bộ đệm 1002)
    for n in (1, 63, 64, 65, 255, 256, 257, 511, 512, 513, 998, 999, 1000):
        T.append((f"edge_line_len_{n}", "a" + line(rng, n - 1) + "\nx\n" if n > 1 else "a\nx\n"))
    T.append(("edge_several_max_lines", "".join(line(rng, 1000) + "\n" for _ in range(6))))
    T.append(("edge_max_line_no_final_newline", "z" * 1000))
    T.append(("edge_empty_input", ""))
    T.append(("edge_only_empty_lines", "\n\n\n\n"))
    T.append(("edge_single_newline", "\n"))
    T.append(("edge_single_char_no_newline", "x"))
    T.append(("edge_trailing_spaces", "ab   \ncd\t\t\n \n"))
    T.append(("edge_leading_empty_line", "\nfirst after empty\n"))
    T.append(("edge_no_final_newline", "dong 1\ndong 2\ndong cuoi khong co xuong dong"))
    T.append(("edge_empty_line_in_middle", "a\n\nb\n\n\nc\n"))
    T.append(("stream_many_lines_5000", "".join(line(rng, rng.randint(0, 60)) + "\n" for _ in range(5000))))
    T.append(("robust_mixed_lengths", "".join(line(rng, rng.choice([0, 1, 5, 100, 999, 1000])) + "\n" for _ in range(60))))
    T.append(("stress_100000_lines", "ab\n" * 100000))
    T.append(("stress_big_lines", "".join(line(rng, 1000) + "\n" for _ in range(2000))))
    return T
