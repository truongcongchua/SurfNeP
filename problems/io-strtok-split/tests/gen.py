"""Sinh test cho io-strtok-split. Chạy: python judge/judge.py gentests problems/io-strtok-split
Oracle độc lập: split của Python rồi lọc phần tử rỗng."""


def expected(data):
    out = []
    lines = data.decode("latin-1").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    for ln, line in enumerate(lines, 1):
        line = line[:-1] if line.endswith("\r") else line
        recs = [r for r in line.split(";") if r != ""]
        for i, r in enumerate(recs, 1):
            fs = [f for f in r.split(",") if f != ""]
            out.append(f"L{ln} R{i}: {len(fs)}" + "".join(f" [{f}]" for f in fs))
        if not recs:
            out.append(f"L{ln} none")
        out.append(f"L{ln} src={line}")
    return "\n".join(out) + ("\n" if out else "")


def word(rng):
    return "".join(rng.choice("abcxyz019 -_.") for _ in range(rng.randint(1, 8)))


def generate(rng):
    T = []
    T.append(("basic_one_record", "a,b,c\n"))
    T.append(("basic_two_records", "a,b,c;d,e\n"))
    T.append(("basic_three_lines", "x,y;z\nm;n,o\np\n"))
    T.append(("basic_fields_with_spaces", "ha noi,sai gon;da nang, hue \n"))
    T.append(("edge_double_delimiters", "a,,b\na;;b\n,,,a,,,\n;;;a;;;\n"))
    T.append(("edge_only_delimiters", ";;;\n,,,\n;,;,\n,;,;\n"))
    T.append(("edge_record_without_fields", "a,b;,,;c\n,;,\n"))
    T.append(("edge_leading_trailing", ",a,b,;;c;\n;,a\nb,;\n"))
    T.append(("edge_blank_line", "\n"))
    T.append(("edge_blank_lines_mixed", "a\n\nb;c\n\n\nd,e\n"))
    T.append(("edge_empty_input", ""))
    T.append(("edge_single_field", "a\n"))
    T.append(("edge_single_char_delims", ",\n;\nx\n"))
    T.append(("edge_spaces_only_field", " , ; \n"))
    T.append(("stream_crlf", "a,b;c\r\nd\r\n\r\n;;\r\n"))
    T.append(("stream_no_final_newline", "a,b;c,d\ne;f"))
    T.append(("edge_100_fields_one_record", ",".join(f"f{i}" for i in range(100)) + "\n"))
    T.append(("edge_100_fields_with_gaps", ",,".join(f"f{i}" for i in range(100)) + "\n"))
    T.append(("edge_many_records", ";".join(f"r{i},v{i}" for i in range(120)) + "\n"))
    T.append(("edge_long_line_1000", ";".join("x," * 49 + "y" for _ in range(10)) + "\n"))
    T.append(("edge_long_single_field", "z" * 1000 + "\n"))
    T.append(("edge_fields_numeric", "1,2,3;4,5;6\n10,20;30,,40;;50\n"))
    T.append(("edge_nested_state_trap", "a,b;c,d;e,f;g,h\n"))
    lines = []
    for _ in range(200):
        recs = []
        for _ in range(rng.randint(0, 6)):
            recs.append(",".join(rng.choice([word(rng), "", word(rng)]) for _ in range(rng.randint(0, 6))))
        lines.append(rng.choice([";", ";;"]).join(recs))
    T.append(("robust_random_200", "\n".join(lines) + "\n"))
    T.append(("stress_20000_lines", "".join(";".join(",".join(f"v{rng.randint(0, 99)}" for _ in range(rng.randint(1, 5)))
                                                for _ in range(rng.randint(1, 5))) + "\n" for _ in range(20000))))
    return T
