"""Kiểm tra nhanh KHÔNG cần Docker cho bài stdio: biên dịch solution.c (và mọi mutant), chạy với từng test của gen.py
và so với oracle. Dùng trong WSL: python3 judge/localcheck.py problems/<id> [--mutants] [tệp.c ...].
solution.c phải khớp mọi test; mỗi mutant phải lệch ít nhất một test."""
import os
import random
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def build(src_path):
    exe = os.path.join(tempfile.mkdtemp(), "a.out")
    r = subprocess.run(["gcc", "-std=gnu11", "-O1", "-Wall", "-Wextra", src_path, "-o", exe], capture_output=True, text=True)
    return exe, r


def mismatches(exe, tests, gen):
    bad = []
    for name, data in tests:
        try:
            out = subprocess.run([exe], input=data, capture_output=True, timeout=20).stdout.decode("latin-1")
        except subprocess.TimeoutExpired:
            bad.append((name, "timeout"))
            continue
        want = gen.expected(data)
        if out != want:
            ol, wl = out.split("\n"), want.split("\n")
            i = next((k for k in range(min(len(ol), len(wl))) if ol[k] != wl[k]), min(len(ol), len(wl)))
            bad.append((name, i, ol[i:i + 1], wl[i:i + 1]))
    return bad


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    d = os.path.abspath(args[0])
    do_mut = "--mutants" in sys.argv
    srcs = args[1:] or [os.path.join(d, "solution.c")]
    sys.path.insert(0, os.path.join(d, "tests"))
    import gen  # noqa: PLC0415
    tests = gen.generate(random.Random(1234))
    fail = 0
    for src in srcs:
        exe, r = build(src)
        if r.returncode:
            print("COMPILE ERROR", src, r.stderr[:2000])
            return 2
        if r.stderr.strip():
            print("warnings:", r.stderr[:800])
        bad = mismatches(exe, tests, gen)
        print(f"{os.path.basename(src)}: {len(tests) - len(bad)}/{len(tests)} khớp oracle")
        for b in bad[:8]:
            print("  LỆCH", b)
        fail += len(bad)
    if do_mut:
        import judge  # noqa: PLC0415
        alive = []
        for mid, why, src in judge.load_mutants(d):
            p = os.path.join(tempfile.mkdtemp(), "m.c")
            with open(p, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(src)
            exe, r = build(p)
            if r.returncode:
                print("  mutant", mid, "KHÔNG BIÊN DỊCH ĐƯỢC:", r.stderr[:300])
                fail += 1
                continue
            bad = mismatches(exe, tests, gen)
            if not bad:
                alive.append(mid)
        print(f"mutants: {len(judge.load_mutants(d)) - len(alive)} bị giết, {len(alive)} sống sót: {alive}")
        fail += len(alive)
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
