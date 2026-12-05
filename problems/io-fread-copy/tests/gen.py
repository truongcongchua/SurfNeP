"""Sinh test cho io-fread-copy. Chạy: python judge/judge.py gentests problems/io-fread-copy
Oracle độc lập: judge/runner/iosim.py."""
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
        if src not in self.files or not self.can_create(dst):
            ret = -1
        else:
            data = self.files[src]
            self.create(dst, data)
            ret = len(data)
        if not quiet:
            self.emit("ret=%d" % ret)
        return ret


def expected(data):
    return Sim().run(data)


def W(name, data):
    return "W %s %s\n" % (name, iosim.hexs(data))


def generate(rng):
    T = []
    T.append(("basic_five_bytes", W("a.bin", bytes([0, 1, 255, 0, 10])) + "CALL a.bin b.bin\nCAT b.bin\n"))
    T.append(("basic_text", W("a.bin", b"hello binary world\n") + "CALL a.bin b.bin\nCAT b.bin\n"))
    T.append(("basic_all_256_values", W("a.bin", bytes(range(256))) + "CALL a.bin b.bin\nHASH b.bin\n"))
    T.append(("edge_empty_file", W("a.bin", b"") + "CALL a.bin b.bin\nCAT b.bin\nEXISTS b.bin\n"))
    T.append(("edge_one_byte", W("a.bin", b"\x00") + "CALL a.bin b.bin\nCAT b.bin\n"))
    T.append(("edge_nul_only_100", W("a.bin", b"\x00" * 100) + "CALL a.bin b.bin\nHASH b.bin\n"))
    T.append(("edge_ff_bytes", W("a.bin", b"\xff" * 300 + b"\x00\xff") + "CALL a.bin b.bin\nHASH b.bin\n"))
    T.append(("edge_nul_first_and_last", W("a.bin", b"\x00abc\x00def\x00") + "CALL a.bin b.bin\nCAT b.bin\n"))
    for size in (255, 256, 257, 1023, 1024, 1025, 4095, 4096, 4097, 8191, 8192, 8193, 65535, 65536, 65537):
        T.append((f"edge_size_{size}", "GEN a.bin %d %d\nCALL a.bin b.bin\nHASH b.bin\n" % (size, 1000 + size % 97)))
    T.append(("edge_missing_src_no_dst", "CALL nofile.bin out.bin\nEXISTS out.bin\n"))
    T.append(("edge_missing_src_keeps_old_dst", W("out.bin", b"old data") + "CALL nofile.bin out.bin\nCAT out.bin\n"))
    T.append(("edge_dst_in_missing_dir", W("a.bin", b"abc") + "CALL a.bin nodir/b.bin\nEXISTS nodir/b.bin\nCALL a.bin ok.bin\nCAT ok.bin\n"))
    T.append(("edge_dst_replaced_not_appended", W("a.bin", b"NEW") + W("b.bin", b"OLDOLDOLDOLD") + "CALL a.bin b.bin\nCAT b.bin\n"))
    T.append(("edge_dst_longer_than_new", W("a.bin", b"x") + "GEN b.bin 20000 5\nCALL a.bin b.bin\nCAT b.bin\n"))
    T.append(("edge_copy_chain", W("a.bin", bytes(range(200))) + "CALL a.bin b.bin\nCALL b.bin c.bin\nCALL c.bin d.bin\nHASH d.bin\n"))
    T.append(("edge_returns_exact_byte_count", "".join("GEN a.bin %d 7\nCALL a.bin b.bin\n" % n for n in (1, 2, 3, 4095, 4096, 4097, 9000))))
    # rò fd
    T.append(("robust_repeat_300_success", W("a.bin", bytes(range(100))) + "REPEAT 300 CALL a.bin b.bin\nHASH b.bin\n"))
    T.append(("robust_repeat_300_missing_src", "REPEAT 300 CALL nofile.bin out.bin\nEXISTS out.bin\n"))
    T.append(("robust_repeat_300_dst_error", W("a.bin", b"abc") + "REPEAT 300 CALL a.bin nodir/b.bin\nCALL a.bin ok.bin\nCAT ok.bin\n"))
    T.append(("robust_flush_visible_immediately", W("a.bin", b"short") + "CALL a.bin b.bin\nCAT b.bin\n"))
    for k in range(3):
        T.append((f"robust_random_size_{k}", "GEN a.bin %d %d\nCALL a.bin b.bin\nHASH b.bin\n" % (rng.randint(0, 30000), rng.randint(1, 10 ** 6))))
    T.append(("stress_2mb", "GEN a.bin 2097152 99\nCALL a.bin b.bin\nHASH b.bin\n"))
    T.append(("stress_2mb_plus_odd", "GEN a.bin 2097153 77\nCALL a.bin b.bin\nHASH b.bin\n"))
    return T
