"""Sinh test cho io-fgetc-wc. Chạy: python judge/judge.py gentests problems/io-fgetc-wc
Oracle độc lập: đếm bằng Python trên bytes."""


def expected(data):
    words, inw = 0, False
    for b in data:
        if b in (32, 9, 10, 13):
            inw = False
        elif not inw:
            inw = True
            words += 1
    nl = data.count(b"\n")
    return f"{len(data)} {nl} {words}\n"


def generate(rng):
    T = []
    T.append(("basic_hello_world", "hello world\n  xin chao \n"))
    T.append(("basic_three_words", "a b c\n"))
    T.append(("basic_tabs", "a\tb\t\tc\n"))
    T.append(("basic_crlf", "dong1 x\r\ndong2 y\r\n"))
    T.append(("edge_empty", ""))
    T.append(("edge_only_newlines", "\n\n\n\n\n"))
    T.append(("edge_only_spaces", "     \t \r \n"))
    T.append(("edge_single_byte", "x"))
    T.append(("edge_single_newline", "\n"))
    T.append(("edge_no_final_newline", "mot hai ba"))
    T.append(("edge_word_then_newline", "word\n"))
    T.append(("edge_cr_only_separators", "a\rb\rc\rd"))
    T.append(("edge_ff_byte_only", b"\xff"))
    T.append(("edge_ff_in_middle", b"abc\xffdef ghi\n"))
    T.append(("edge_many_ff", b"\xff" * 50 + b"\n" + b"\xff \xff\n"))
    T.append(("edge_nul_byte_only", b"\x00"))
    T.append(("edge_nul_in_middle", b"ab\x00cd ef\n\x00\n"))
    T.append(("edge_nul_separated_words", b"a\x00b\x00c"))
    T.append(("edge_vt_ff_are_word_bytes", b"a\x0bb\x0cc d\n"))
    T.append(("robust_all_256_bytes", bytes(range(256)) * 3))
    T.append(("robust_all_256_bytes_shuffled", bytes(rng.randrange(256) for _ in range(5000))))
    for k in range(5):
        alphabet = rng.choice([b"ab \n", b"a\xff \n\r\t", b"\x00\xff\n ", bytes(range(256))])
        T.append((f"robust_random_{k}", bytes(rng.choice(alphabet) for _ in range(rng.randint(50, 4000)))))
    T.append(("edge_long_single_word", b"w" * 100000))
    T.append(("stream_many_short_lines", b"a\n" * 30000))
    T.append(("stress_3mb_random", bytes(rng.choice(b"abcdef \n\t\xff") for _ in range(3 << 20))))
    T.append(("stress_all_newlines_1mb", b"\n" * (1 << 20)))
    return T
