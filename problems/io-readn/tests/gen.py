"""Sinh test cho io-readn. Chạy: python judge/judge.py gentests problems/io-readn
Dòng 1: "chunk delay_ms seed" (chunk = 0: mảnh ngẫu nhiên 1..32); dòng 2: dãy kích thước; sau đó là dữ liệu thô.
Oracle độc lập: kết quả không phụ thuộc cách chia mảnh, chỉ cần cắt dữ liệu theo các kích thước."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "judge", "runner"))
import iosim  # noqa: E402


def expected(data):
    first, _, rest = data.partition(b"\n")
    sizes_line, _, body = rest.partition(b"\n")
    pos, out = 0, []
    for tok in sizes_line.split():
        n = int(tok)
        chunk = body[pos:pos + n]
        pos += len(chunk)
        line = "want=%d got=%d" % (n, len(chunk))
        if chunk:
            line += " hash=%016x head=%s" % (iosim.fnv(chunk), iosim.show(chunk[:16]))
        out.append(line)
    out.append("tail got=%d" % (1 if pos < len(body) else 0))
    return "\n".join(out) + "\n"


def case(chunk, delay, seed, sizes, body):
    return ("%d %d %d\n" % (chunk, delay, seed) + " ".join(map(str, sizes)) + "\n").encode() + body


def rb(rng, n):
    return bytes(rng.randrange(256) for _ in range(n))


def generate(rng):
    T = []
    T.append(("basic_exact_whole", case(0, 0, 1, [10], b"0123456789")))
    T.append(("basic_pieces_one_byte", case(1, 0, 1, [5, 5], b"abcdefghij")))
    T.append(("basic_three_messages", case(3, 0, 1, [4, 6, 2], b"abcd" + b"efghij" + b"kl")))
    T.append(("edge_zero_size", case(4, 0, 1, [0, 0, 3, 0], b"abc")))
    T.append(("edge_only_zero_sizes", case(4, 0, 1, [0, 0, 0], b"abc")))
    T.append(("edge_empty_stream", case(4, 0, 1, [5, 0, 1], b"")))
    T.append(("edge_eof_in_the_middle", case(2, 0, 1, [4, 10], b"abc" + b"defgh")))
    T.append(("edge_eof_exactly_at_boundary", case(3, 0, 1, [3, 3, 3], b"abcdef")))
    T.append(("edge_request_more_than_available", case(5, 0, 1, [100], b"only 20 bytes here..")))
    T.append(("edge_after_eof_zero_again", case(2, 0, 1, [2, 5, 5, 5], b"abcd")))
    T.append(("edge_leftover_after_requests", case(2, 0, 1, [3], b"abcdefghij")))
    T.append(("edge_one_byte_requests", case(1, 0, 1, [1] * 20, b"abcdefghijklmnopqrst")))
    T.append(("edge_big_chunk_small_requests", case(1000, 0, 1, [1, 2, 3, 4, 5, 6, 7], b"x" * 28)))
    T.append(("edge_request_larger_than_pipe_buffer", case(0, 0, 7, [70000], rb(rng, 70000))))
    T.append(("edge_request_exactly_4096_and_4097", case(0, 0, 7, [4096, 4097], rb(rng, 8193))))
    T.append(("stream_random_chunks_a", case(0, 0, 11, [10, 20, 30, 40, 50], rb(rng, 150))))
    T.append(("stream_random_chunks_b", case(0, 0, 29, [1, 100, 1, 100, 1, 100], rb(rng, 303))))
    T.append(("stream_slow_byte_by_byte", case(1, 2, 1, [8, 8], b"slow data stream"[:16])))
    T.append(("stream_delay_between_chunks", case(4, 3, 1, [12, 4], b"0123456789abcdef")))
    T.append(("robust_nul_bytes", case(2, 0, 1, [5, 5], b"a\x00b\x00c" + b"\x00\x00\x00\x00\x00")))
    T.append(("robust_all_byte_values", case(0, 0, 3, [256, 256], bytes(range(256)) * 2)))
    T.append(("robust_newline_bytes_in_data", case(3, 0, 1, [6, 6], b"a\nb\r\nc\n\r\n\n\n")))
    for k in range(5):
        total = rng.randint(50, 3000)
        sizes, left = [], total
        while left > 0:
            s = min(left, rng.choice([0, 1, 2, 7, 64, 500, 2000]))
            sizes.append(s)
            left -= s
        sizes.append(rng.randint(0, 40))
        T.append((f"robust_random_{k}", case(rng.choice([0, 1, 3, 17, 64]), 0, rng.randint(1, 10 ** 6), sizes, rb(rng, total))))
    T.append(("stress_200kb_many_messages", case(0, 0, 31337, [rng.choice([1, 100, 1000, 4000]) for _ in range(80)], rb(rng, 200000))))
    T.append(("stress_100000_one_byte_requests", case(0, 0, 5, [1] * 4000, rb(rng, 4000))))
    return T
