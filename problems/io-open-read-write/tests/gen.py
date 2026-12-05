"""Sinh test cho io-open-read-write. Chạy: python judge/judge.py gentests problems/io-open-read-write
Oracle độc lập: judge/runner/iosim.py. Tệp mới có quyền 0644 (umask 022 trong harness), tệp cũ giữ quyền."""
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
    T.append(("basic_five_bytes", W("a.bin", bytes([0, 1, 255, 0, 10])) + "CALL a.bin b.bin\nCAT b.bin\nMODE b.bin\n"))
    T.append(("basic_text", W("a.bin", b"hello fd world\n") + "CALL a.bin b.bin\nCAT b.bin\n"))
    T.append(("basic_all_256_values", W("a.bin", bytes(range(256))) + "CALL a.bin b.bin\nHASH b.bin\n"))
    T.append(("edge_mode_of_new_file", W("a.bin", b"abc") + "CALL a.bin new.bin\nMODE new.bin\n"))
    T.append(("edge_mode_of_new_empty_file", W("a.bin", b"") + "CALL a.bin new.bin\nMODE new.bin\nEXISTS new.bin\n"))
    T.append(("edge_empty_file", W("a.bin", b"") + "CALL a.bin b.bin\nCAT b.bin\nEXISTS b.bin\n"))
    T.append(("edge_one_byte", W("a.bin", b"\x00") + "CALL a.bin b.bin\nCAT b.bin\n"))
    T.append(("edge_nul_only_100", W("a.bin", b"\x00" * 100) + "CALL a.bin b.bin\nHASH b.bin\n"))
    for size in (4095, 4096, 4097, 8192, 8193, 65536):
        T.append((f"edge_size_{size}", "GEN a.bin %d %d\nCALL a.bin b.bin\nHASH b.bin\n" % (size, 500 + size % 89)))
    T.append(("edge_missing_src_no_dst", "CALL nofile.bin out.bin\nEXISTS out.bin\n"))
    T.append(("edge_missing_src_keeps_old_dst", W("out.bin", b"old data") + "CALL nofile.bin out.bin\nCAT out.bin\n"))
    T.append(("edge_dst_in_missing_dir", W("a.bin", b"abc") + "CALL a.bin nodir/b.bin\nEXISTS nodir/b.bin\nCALL a.bin ok.bin\nCAT ok.bin\n"))
    T.append(("edge_dst_exists_is_replaced", W("a.bin", b"NEW") + W("b.bin", b"OLDOLDOLDOLD") + "CALL a.bin b.bin\nCAT b.bin\n"))
    T.append(("edge_dst_longer_than_new", W("a.bin", b"x") + "GEN b.bin 20000 5\nCALL a.bin b.bin\nCAT b.bin\n"))
    T.append(("edge_dst_exists_keeps_mode", W("a.bin", b"x") + W("b.bin", b"old") + "CALL a.bin b.bin\nMODE b.bin\n"))
    T.append(("edge_copy_twice", W("a.bin", bytes(range(50))) + "CALL a.bin b.bin\nCALL a.bin b.bin\nCAT b.bin\n"))
    T.append(("edge_returns_exact_byte_count", "".join("GEN a.bin %d 7\nCALL a.bin b.bin\n" % n for n in (1, 2, 4095, 4096, 4097, 9000))))
    T.append(("robust_repeat_300_success", W("a.bin", bytes(range(100))) + "REPEAT 300 CALL a.bin b.bin\nHASH b.bin\n"))
    T.append(("robust_repeat_300_missing_src", "REPEAT 300 CALL nofile.bin out.bin\nEXISTS out.bin\n"))
    T.append(("robust_repeat_300_dst_error", W("a.bin", b"abc") + "REPEAT 300 CALL a.bin nodir/b.bin\nCALL a.bin ok.bin\nCAT ok.bin\n"))
    T.append(("robust_data_visible_immediately", W("a.bin", b"short") + "CALL a.bin b.bin\nCAT b.bin\n"))
    for k in range(3):
        T.append((f"robust_random_size_{k}", "GEN a.bin %d %d\nCALL a.bin b.bin\nHASH b.bin\n" % (rng.randint(0, 30000), rng.randint(1, 10 ** 6))))
    T.append(("stress_2mb", "GEN a.bin 2097152 99\nCALL a.bin b.bin\nHASH b.bin\n"))
    T.append(("stress_2mb_plus_odd", "GEN a.bin 2097153 77\nCALL a.bin b.bin\nHASH b.bin\n"))
    return T
