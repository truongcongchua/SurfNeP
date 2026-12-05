"""Sinh test cho io-memmove-buffer. Chạy: python judge/judge.py gentests problems/io-memmove-buffer
Dòng đầu: "chunk seed" (chunk = 0: mảnh ngẫu nhiên 1..40), sau đó là dữ liệu thô.
Oracle độc lập: kết quả không phụ thuộc cách chia mảnh, nên chỉ cần split theo b"\\n"."""


def show(b):
    out = []
    for c in b:
        if c == 10:
            out.append("\\n")
        elif c == 13:
            out.append("\\r")
        elif c == 0:
            out.append("\\0")
        elif c < 32 or c > 126:
            out.append("\\x%02x" % c)
        else:
            out.append(chr(c))
    return "".join(out)


def expected(data):
    _, _, body = data.partition(b"\n")
    parts = body.split(b"\n")
    tail = parts.pop()
    out = ["%d:%s" % (len(p), show(p)) for p in parts]
    out.append("LEFT %d [%s]" % (len(tail), show(tail)))
    return "\n".join(out) + "\n"


def case(chunk, body, seed=1):
    return ("%d %d\n" % (chunk, seed)).encode() + (body if isinstance(body, bytes) else body.encode())


def text_line(rng, n, alphabet=b"abcdefghij klmnop0123456789"):
    return bytes(rng.choice(alphabet) for _ in range(n))


def lines_blob(rng, count, lo, hi, alphabet=b"abcdefghij klmnop0123456789"):
    return b"".join(text_line(rng, rng.randint(lo, hi), alphabet) + b"\n" for _ in range(count))


def generate(rng):
    T = []
    T.append(("basic_whole_lines_one_chunk", case(256, "alpha\nbeta\ngamma\n")))
    T.append(("basic_line_split_in_chunks", case(3, "hello world\nsecond line\n")))
    T.append(("basic_many_lines_per_chunk", case(200, lines_blob(rng, 30, 1, 12))))
    T.append(("basic_partial_tail_kept", case(5, "abc\ndef\nghi")))
    T.append(("edge_empty_input", case(10, b"")))
    T.append(("edge_only_newline", case(1, "\n")))
    T.append(("edge_only_newlines", case(7, "\n" * 40)))
    T.append(("edge_no_newline_at_all", case(4, "no newline here")))
    T.append(("edge_newline_first_in_chunk", case(5, "abcd\nefgh\nijkl\nmnop\n")))
    T.append(("edge_newline_last_in_chunk", case(5, "abcd\nabcd\nabcd\n")))
    T.append(("edge_newline_at_chunk_boundary_mix", case(4, "abc\nabcde\n\nxy\nz\n")))
    T.append(("edge_empty_lines_between", case(6, "a\n\n\nb\n\nc\n")))
    for L in (254, 255):
        T.append((f"edge_line_len_{L}_chunk_256", case(256, b"x" * L + b"\n" + b"y" * L + b"\n" + b"z" * L)))
        T.append((f"edge_line_len_{L}_chunk_1", case(1, b"q" * L + b"\nr\n" + b"s" * L)))
    T.append(("edge_tail_255_then_complete", case(256, b"a" * 255 + b"\n" + b"b" * 255)))
    T.append(("edge_tail_255_across_chunks", case(100, b"a" * 255 + b"\n" + b"b" * 255 + b"\n")))
    T.append(("edge_chunk_1_byte_by_byte", case(1, "ab\ncd\n\nef")))
    T.append(("edge_chunk_256_max", case(256, lines_blob(rng, 12, 20, 60))))
    T.append(("stream_random_chunks_a", case(0, lines_blob(rng, 60, 0, 80), 11)))
    T.append(("stream_random_chunks_b", case(0, lines_blob(rng, 60, 0, 255), 29)))
    T.append(("stream_random_chunks_c", case(0, lines_blob(rng, 120, 0, 20), 777)))
    T.append(("stream_partial_tail_after_random", case(0, lines_blob(rng, 40, 1, 40) + b"unfinished", 4242)))
    T.append(("robust_nul_bytes", case(5, b"a\x00b\n\x00\x00\n\n\x00c")))
    T.append(("robust_nul_first_byte_of_line", case(3, b"\x00abc\n\x00\n\x00x")))
    T.append(("robust_nul_only_lines", case(2, b"\x00\n\x00\x00\n\x00\x00\x00\n")))
    T.append(("robust_cr_kept", case(4, b"a\r\nb\r\n\r\n\rc\n\r")))
    T.append(("robust_high_bytes", case(0, b"\xff\xfe\n\x80\x81\x82\n\xc3\xa9\n", 5)))
    T.append(("robust_all_bytes_but_newline", case(0, bytes(c for c in range(256) if c != 10) + b"\n" + bytes(c for c in range(255, -1, -1) if c != 10), 9)))
    for k in range(5):
        alpha = rng.choice([b"ab\n", b"a\x00\n\r", b"\x00\n", bytes(range(256))])
        body = bytes(rng.choice(alpha) for _ in range(rng.randint(100, 2500)))
        # bảo đảm mỗi dòng <= 255 byte
        fixed = []
        for part in body.split(b"\n"):
            fixed.append(part[:255])
        T.append((f"robust_random_{k}", case(rng.choice([0, 1, 2, 7, 64, 255, 256]), b"\n".join(fixed), rng.randint(1, 10 ** 6))))
    T.append(("stress_600kb_random_chunks", case(0, lines_blob(rng, 6000, 0, 190), 31337)))
    T.append(("stress_many_tiny_lines", case(256, b"a\n" * 100000)))
    T.append(("stress_byte_by_byte_100kb", case(1, lines_blob(rng, 3000, 0, 60))))
    return T
