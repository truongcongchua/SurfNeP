"""Sinh test cho thread-sum-array. Chạy: python judge/judge.py gentests problems/thread-sum-array
Oracle (expected) viết độc lập với solution.c."""


def expected(data):
    toks = data.decode("latin-1").split()
    if len(toks) < 2:
        return ""
    n, t = int(toks[0]), int(toks[1])
    a = [int(x) for x in toks[2:2 + n]]
    parts = []
    for i in range(t):
        lo, hi = i * n // t, (i + 1) * n // t
        parts.append(sum(a[lo:hi]))
    out = [f"part {i}: {s}" for i, s in enumerate(parts)]
    out.append(f"total: {sum(parts)}")
    return "\n".join(out) + "\n"


def fmt(vals, t, sep="\n"):
    return f"{len(vals)} {t}\n" + sep.join(str(v) for v in vals) + "\n"


def generate(rng):
    T = []
    big = 10 ** 9
    # basic
    T.append(("basic_seven_three", fmt([1, 2, 3, 4, 5, 6, 7], 3)))
    T.append(("basic_divisible", fmt(list(range(1, 13)), 4)))
    T.append(("basic_negatives", fmt([-5, 3, -2, 8, -1, -1], 2)))
    T.append(("basic_one_thread", fmt([10, 20, 30, 40], 1)))
    T.append(("basic_each_own", fmt([1, 10, 100, 1000, 10000], 5)))
    T.append(("basic_not_divisible_10_4", fmt(list(range(1, 11)), 4)))
    T.append(("basic_not_divisible_100_7", fmt([i * i for i in range(100)], 7)))
    # edge
    T.append(("edge_n_zero", "0 3\n"))
    T.append(("edge_n_zero_t1", "0 1\n"))
    T.append(("edge_n_zero_t16", "0 16\n"))
    T.append(("edge_n_one_t1", "1 1\n42\n"))
    T.append(("edge_n_one_t4", "1 4\n42\n"))
    T.append(("edge_n_less_than_t", fmt([5, 6, 7], 16)))
    T.append(("edge_n_eq_t", fmt(list(range(1, 17)), 16)))
    T.append(("edge_n_eq_t_plus_1", fmt(list(range(1, 18)), 16)))
    T.append(("edge_n_two_t_three", fmt([-7, 9], 3)))
    T.append(("edge_max_values", fmt([big] * 20, 4)))
    T.append(("edge_min_values", fmt([-big] * 20, 4)))
    T.append(("edge_alternating_extremes", fmt([big, -big] * 10, 3)))
    T.append(("edge_sum_over_int", fmt([big] * 5, 2)))
    T.append(("edge_zeros", fmt([0] * 33, 5)))
    T.append(("edge_t_16_n_100", fmt([rng.randint(-1000, 1000) for _ in range(100)], 16)))
    T.append(("edge_t_16_n_17", fmt([rng.randint(-1000, 1000) for _ in range(17)], 16)))
    T.append(("edge_t_15_n_31", fmt([rng.randint(-1000, 1000) for _ in range(31)], 15)))
    # stream
    T.append(("stream_one_line", fmt([4, 5, 6, 7, 8, 9], 3, sep=" ")))
    T.append(("stream_crlf", "5 2\r\n1\r\n2\r\n3\r\n4\r\n5\r\n"))
    T.append(("stream_no_final_newline", "4 2\n1\n2\n3\n4"))
    T.append(("stream_blank_lines", "\n\n6 3\n\n  1 2  \n\n\t3\n4 5\n\n6\n"))
    T.append(("stream_header_split", "5\n2\n1 2 3 4 5\n"))
    # robust / stress: nhiều cỡ, mỗi cỡ nhiều lần để bắt lỗi chạy đua
    for k, (n, t) in enumerate([(100000, 1), (100000, 16), (99999, 16), (100000, 7), (65537, 13), (32768, 8)]):
        T.append((f"stress_n{n}_t{t}", fmt([rng.randint(-big, big) for _ in range(n)], t)))
    T.append(("stress_all_max_100000_t16", fmt([big] * 100000, 16)))
    T.append(("stress_all_min_100000_t3", fmt([-big] * 100000, 3)))
    T.append(("stress_n100000_t1_ones", fmt([1] * 100000, 1)))
    for k in range(6):
        n = rng.randint(1, 3000)
        t = rng.randint(1, 16)
        T.append((f"robust_random_{k}", fmt([rng.randint(-big, big) for _ in range(n)], t)))
    for k in range(4):
        n = rng.randint(0, 40)
        t = rng.randint(1, 16)
        T.append((f"robust_small_{k}", fmt([rng.randint(-50, 50) for _ in range(n)], t)))
    return [(n, d.encode("latin-1")) for n, d in T]
