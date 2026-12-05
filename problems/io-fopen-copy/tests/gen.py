"""Sinh test cho io-fopen-copy. Chạy: python judge/judge.py gentests problems/io-fopen-copy
Oracle độc lập: judge/runner/iosim.py (mô phỏng hệ tệp bằng Python)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "judge", "runner"))
import iosim  # noqa: E402


class Sim(iosim.Sim):
    def command(self, line, f, quiet):
        if f[0] != "CALL":
            raise ValueError(line)
        src, dst = f[1], f[2]
        if src not in self.files:
            ret = -1
        elif not self.can_create(dst):
            ret = -1
        else:
            data = self.files[src]
            ret = data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)
            self.create(dst, data.translate(UPPER))
        if not quiet:
            self.emit("ret=%d" % ret)
        return ret


UPPER = bytes(c - 32 if 97 <= c <= 122 else c for c in range(256))


def expected(data):
    return Sim().run(data)


def W(name, data):
    return "W %s %s\n" % (name, iosim.hexs(data))


def text(rng, n, alphabet=b"abcdefghijklmnopqrstuvwxyzABCDEFGHIJ 0123456789.,-_"):
    return bytes(rng.choice(alphabet) for _ in range(n))


def generate(rng):
    T = []
    T.append(("basic_two_lines", W("a.txt", b"Hello\nworld\n") + "CALL a.txt b.txt\nCAT b.txt\n"))
    T.append(("basic_no_final_newline", W("a.txt", b"Hello\nworld 42") + "CALL a.txt b.txt\nCAT b.txt\n"))
    T.append(("basic_mixed_chars", W("a.txt", b"abc XYZ 123 !@# \xc3\xa9\xe1\xbb\x87 z\n") + "CALL a.txt b.txt\nCAT b.txt\n"))
    T.append(("edge_empty_file", W("a.txt", b"") + "CALL a.txt b.txt\nCAT b.txt\nEXISTS b.txt\n"))
    T.append(("edge_single_newline", W("a.txt", b"\n") + "CALL a.txt b.txt\nCAT b.txt\n"))
    T.append(("edge_only_newlines", W("a.txt", b"\n\n\n\n") + "CALL a.txt b.txt\nCAT b.txt\n"))
    T.append(("edge_single_char", W("a.txt", b"q") + "CALL a.txt b.txt\nCAT b.txt\n"))
    T.append(("edge_missing_src_no_dst", "CALL nofile.txt out.txt\nEXISTS out.txt\n"))
    T.append(("edge_missing_src_keeps_old_dst", W("out.txt", b"old content\n") + "CALL nofile.txt out.txt\nCAT out.txt\n"))
    T.append(("edge_dst_in_missing_dir", W("a.txt", b"abc\n") + "CALL a.txt nodir/b.txt\nEXISTS nodir/b.txt\nCALL a.txt ok.txt\nCAT ok.txt\n"))
    T.append(("edge_dst_replaced_not_appended", W("a.txt", b"new\n") + W("b.txt", b"OLD OLD OLD OLD OLD\nOLD\n") + "CALL a.txt b.txt\nCAT b.txt\n"))
    T.append(("edge_dst_longer_than_new", W("a.txt", b"x") + W("b.txt", b"z" * 5000) + "CALL a.txt b.txt\nHASH b.txt\n"))
    T.append(("edge_line_exactly_255", W("a.txt", b"a" * 255 + b"\nb\n") + "CALL a.txt b.txt\nHASH b.txt\n"))
    T.append(("edge_line_exactly_256", W("a.txt", b"a" * 256 + b"\nb\n") + "CALL a.txt b.txt\nHASH b.txt\n"))
    T.append(("edge_line_exactly_257", W("a.txt", b"a" * 257 + b"\nb\n") + "CALL a.txt b.txt\nHASH b.txt\n"))
    T.append(("edge_long_line_10000", W("a.txt", text(rng, 10000) + b"\nend") + "CALL a.txt b.txt\nHASH b.txt\n"))
    T.append(("edge_long_line_no_newline", W("a.txt", text(rng, 3000)) + "CALL a.txt b.txt\nHASH b.txt\n"))
    T.append(("edge_many_short_lines", W("a.txt", b"x\n" * 3000) + "CALL a.txt b.txt\nHASH b.txt\n"))
    T.append(("edge_copy_twice_same_dst", W("a.txt", b"first\n") + "CALL a.txt b.txt\nCALL a.txt b.txt\nCAT b.txt\n"))
    T.append(("edge_mode_of_new_file", W("a.txt", b"abc\n") + "CALL a.txt b.txt\nMODE b.txt\n"))
    # rò fd
    T.append(("robust_repeat_300_success", W("a.txt", b"some text\nline 2\n") + "REPEAT 300 CALL a.txt b.txt\nCAT b.txt\n"))
    T.append(("robust_repeat_300_missing_src", "REPEAT 300 CALL nofile.txt out.txt\nEXISTS out.txt\n"))
    T.append(("robust_repeat_300_dst_error", W("a.txt", b"abc\n") + "REPEAT 300 CALL a.txt nodir/b.txt\nCALL a.txt ok.txt\nCAT ok.txt\n"))
    T.append(("robust_flush_visible_immediately", W("a.txt", b"short\n") + "CALL a.txt b.txt\nCAT b.txt\nCALL b.txt c.txt\nCAT c.txt\n"))
    T.append(("robust_all_bytes_except_nul", W("a.txt", bytes(c for c in range(1, 256))) + "CALL a.txt b.txt\nHASH b.txt\n"))
    for k in range(3):
        body = b"\n".join(text(rng, rng.choice([0, 1, 5, 80, 300, 700])) for _ in range(rng.randint(1, 40)))
        if rng.random() < 0.5:
            body += b"\n"
        T.append((f"robust_random_{k}", W("a.txt", body) + "CALL a.txt b.txt\nHASH b.txt\n"))
    T.append(("stress_600kb_file", "GEN raw.bin 20 1\n" + W("a.txt", b"\n".join(text(rng, 120) for _ in range(5000))) + "CALL a.txt b.txt\nHASH b.txt\n"))
    return T
