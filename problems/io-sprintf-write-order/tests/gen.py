"""Sinh test cho io-sprintf-write-order. Chạy: python judge/judge.py gentests problems/io-sprintf-write-order
Oracle độc lập: duyệt dòng, đánh số, cộng độ dài chuỗi Python (thứ tự đầu ra = thứ tự dòng đầu vào)."""

CH = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 %._-|:;,"


def expected(data):
    lines = data.decode("latin-1").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    out, wb, fb = [], 0, 0
    for seq, ln in enumerate(lines, 1):
        ln = ln.split("\r")[0]
        if not ln:
            continue
        text = ln[2:] if len(ln) >= 2 and ln[1] == " " else ""
        if ln[0] == "W":
            rec = "[%d] %s\n" % (seq, text)
            wb += len(rec)
            out.append(rec)
        elif ln[0] == "F":
            rec = "[%d] %s\n" % (seq, text)
            fb += len(rec)
            out.append(rec)
    out.append("W=%d F=%d\n" % (wb, fb))
    return "".join(out)


def rt(rng, n):
    return "".join(rng.choice(CH) for _ in range(n))


def cmd(c, text):
    return f"{c} {text}\n"


def generate(rng):
    T = []
    T.append(("basic_mixed", "W alpha\nF beta\nX ignored\nW 50% done\nF end\n"))
    T.append(("basic_only_w", "W one\nW two\nW three\n"))
    T.append(("basic_only_f", "F one\nF two\nF three\n"))
    T.append(("basic_alternating_wf", "".join(cmd("WF"[k % 2], f"line{k}") for k in range(10))))
    T.append(("basic_alternating_fw", "".join(cmd("FW"[k % 2], f"line{k}") for k in range(10))))
    T.append(("edge_empty_input", ""))
    T.append(("edge_only_unknown", "X a\nY b\nZ c\n"))
    T.append(("edge_blank_lines_count", "\nW a\n\nF b\n\n\nW c\n"))
    T.append(("edge_f_then_w", "F first\nW second\n"))
    T.append(("edge_w_then_f", "W first\nF second\n"))
    T.append(("edge_empty_text", "W \nF \nW x\nF \n"))
    T.append(("edge_text_len_0_and_40", "W \nF " + "t" * 40 + "\nW " + "u" * 40 + "\nF \n"))
    T.append(("edge_percent_directives", "W %s%s%s\nF %s%d%n\nW 50%%\nF %5.2f%%\nW %\nF %x%x%x%x\n"))
    T.append(("edge_lowercase_ignored", "w a\nf b\nW c\nF d\n"))
    T.append(("edge_leading_trailing_spaces", "W   lead\nF trail   \nW  both  \n"))
    T.append(("edge_seq_digits_grow", "".join(cmd("WF"[k % 2], "x") for k in range(1, 1203))))
    T.append(("stream_crlf", "W alpha\r\nF beta\r\nX z\r\nW gamma\r\nF delta\r\n"))
    T.append(("stream_no_final_newline_w", "F first\nW last"))
    T.append(("stream_no_final_newline_f", "W first\nF last"))
    T.append(("robust_long_w_then_f_runs", "".join(cmd("W", rt(rng, rng.randint(0, 40))) for _ in range(50))
                                        + "".join(cmd("F", rt(rng, rng.randint(0, 40))) for _ in range(50))
                                        + "".join(cmd("W", rt(rng, rng.randint(0, 40))) for _ in range(50))))
    T.append(("robust_random_300", "".join(cmd(rng.choice("WWFFX"), rt(rng, rng.randint(0, 40))) for _ in range(300))))
    T.append(("robust_percent_random", "".join(
        cmd(rng.choice("WF"), rt(rng, rng.randint(0, 12)).replace("a", "%s").replace("b", "%n")) for _ in range(120))))
    T.append(("stress_20000_interleaved", "".join(cmd(rng.choice("WF"), rt(rng, rng.randint(0, 40))) for _ in range(20000))))
    T.append(("stress_100000_short", "".join(cmd(rng.choice("WF"), rt(rng, rng.randint(0, 3))) for _ in range(100000))))
    return T
