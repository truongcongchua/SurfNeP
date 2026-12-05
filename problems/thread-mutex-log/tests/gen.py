"""Sinh test cho thread-mutex-log. Chạy: python judge/judge.py gentests problems/thread-mutex-log
Oracle (expected) viết độc lập với solution.c: nếu mutex đúng thì mỗi luồng ghi đủ k ô."""


def expected(data):
    toks = data.decode("latin-1").split()
    if len(toks) < 2:
        return ""
    t, k = int(toks[0]), int(toks[1])
    out = [f"thread {i}: {k}" for i in range(t)]
    out.append(f"total: {t * k}")
    return "\n".join(out) + "\n"


def generate(rng):
    T = []
    # basic
    T.append(("basic_three_four", "3 4\n"))
    T.append(("basic_two_ten", "2 10\n"))
    T.append(("basic_four_100", "4 100\n"))
    T.append(("basic_one_thread", "1 50\n"))
    T.append(("basic_five_one", "5 1\n"))
    # edge
    T.append(("edge_k_zero", "4 0\n"))
    T.append(("edge_k_zero_t16", "16 0\n"))
    T.append(("edge_k_zero_t1", "1 0\n"))
    T.append(("edge_one_one", "1 1\n"))
    T.append(("edge_t16_k1", "16 1\n"))
    T.append(("edge_t16_k5000", "16 5000\n"))
    T.append(("edge_t1_k5000", "1 5000\n"))
    T.append(("edge_t2_k5000", "2 5000\n"))
    T.append(("edge_t15_k5000", "15 5000\n"))
    T.append(("edge_t16_k4999", "16 4999\n"))
    T.append(("edge_t16_k2", "16 2\n"))
    # stream
    T.append(("stream_header_split", "4\n1000\n"))
    T.append(("stream_crlf", "3 500\r\n"))
    T.append(("stream_extra_spaces", "  5   300  \n"))
    T.append(("stream_no_final_newline", "6 200"))
    T.append(("stream_blank_lines", "\n\n8\n\n 100\n\n"))
    T.append(("empty_input", ""))
    # robust: nhiều cỡ khác nhau, mỗi cỡ nhiều luồng để bắt lỗi chạy đua
    for k in range(6):
        t = rng.randint(2, 16)
        kk = rng.randint(300, 5000)
        T.append((f"robust_random_{k}", f"{t} {kk}\n"))
    for k in range(4):
        t = rng.randint(1, 16)
        kk = rng.randint(0, 30)
        T.append((f"robust_small_{k}", f"{t} {kk}\n"))
    # stress: nhiều lần cùng cỡ lớn (race hiện ở xác suất cao, không phải chắc chắn từng lần)
    for k in range(6):
        T.append((f"stress_t8_k5000_trial_{k}", "8 5000\n"))
    for k in range(4):
        T.append((f"stress_t16_k5000_trial_{k}", "16 5000\n"))
    for k in range(3):
        T.append((f"stress_t4_k5000_trial_{k}", "4 5000\n"))
    return [(n, d.encode("latin-1")) for n, d in T]
