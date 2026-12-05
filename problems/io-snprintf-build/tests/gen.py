"""Sinh test cho io-snprintf-build. Chạy: python judge/judge.py gentests problems/io-snprintf-build
Oracle độc lập: dựng chuỗi bằng Python, so với 127."""


def message(words):
    return "200 OK %d\n" % len(words) + "".join("%d. %s\n" % (i, w) for i, w in enumerate(words, 1))


def one(line):
    words = [w for w in line.split(" ") if w]
    m = message(words)
    return m if len(m) <= 127 else "413 TOO LARGE %d\n" % len(m)


def expected(data):
    lines = data.decode("latin-1").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return "".join(one(l[:-1] if l.endswith("\r") else l) for l in lines)


def with_length(target):
    """Danh sách từ (mỗi từ 1..60 ký tự) để thông điệp dài đúng `target`."""
    for nw in range(1, 40):
        for size in range(1, 61):
            for last in range(1, 61):
                ws = ["a" * size] * (nw - 1) + ["b" * last]
                if len(message(ws)) == target:
                    return [chr(97 + i % 26) * len(w) for i, w in enumerate(ws)]
    return None


def generate(rng):
    T = []

    def add(name, lines, eol="\n"):
        T.append((name, "".join(l + eol for l in lines)))

    add("basic_few_words", ["hello world", "a", "one two three"])
    add("basic_blank", ["", "   ", " "])
    add("basic_multiple_spaces", ["a   b    c", "  lead", "trail  ", "  both  "])
    for target in (20, 60, 100, 120, 125, 126, 127, 128, 129, 130, 135, 200):
        ws = with_length(target)
        if ws:
            add(f"edge_message_length_{target}", [" ".join(ws), " ".join(ws) + " "])
    add("edge_boundary_127_128_alternate", [" ".join(with_length(127)), " ".join(with_length(128)), " ".join(with_length(127)), " ".join(with_length(128))])
    add("edge_one_long_word_60", ["w" * 60, "w" * 59, "w" * 61 if False else "w" * 60])
    add("edge_two_long_words", ["x" * 60 + " " + "y" * 60, "x" * 50 + " " + "y" * 50])
    add("edge_50_words_of_60", [" ".join(chr(97 + i % 26) * 60 for i in range(50))])
    add("edge_50_one_char_words", [" ".join("a" * 1 for _ in range(50)), " ".join("a" for _ in range(40)), " ".join("a" for _ in range(30))])
    add("edge_digits_in_index_width", [" ".join("w" for _ in range(n)) for n in (8, 9, 10, 11, 12, 15, 20, 25)])
    add("edge_more_than_9_words", [" ".join(f"x{i}" for i in range(n)) for n in (9, 10, 11, 12)])
    add("edge_percent_in_words", ["%s %d %n", "100%", "%%", "a%sb"])
    T.append(("stream_crlf", "".join(l + "\r\n" for l in ["hello world", "", "a b c"] + [" ".join(with_length(127)), " ".join(with_length(128))])))
    T.append(("stream_no_final_newline", "a b\nlast line here"))
    T.append(("edge_empty_input", ""))
    lines = []
    for _ in range(300):
        nw = rng.randint(0, 50)
        lines.append(" ".join("".join(rng.choice("abcxyz09") for _ in range(rng.randint(1, rng.choice([3, 10, 60])))) for _ in range(nw)))
    add("robust_random_300", lines)
    add("stress_20000_lines", [" ".join("w" * rng.randint(1, 8) for _ in range(rng.randint(0, 12))) for _ in range(20000)])
    return T
