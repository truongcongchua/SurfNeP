"""Chấm bài KHÔNG cần Docker: chạy chính judge/runner/run.py ngay trong WSL/Linux, bằng user hiện tại (không đổi sang user
sandbox, không có giới hạn container). Chỉ dùng để soạn bài khi Docker không chạy được; kết quả cuối vẫn nên kiểm bằng Docker.

    python3 judge/localjudge.py selftest [-j N] [--repeat K] problems/<id> ...
    python3 judge/localjudge.py gentests problems/<id>
    python3 judge/localjudge.py run problems/<id> [tệp.c]
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import judge  # noqa: E402

RUNNER = os.path.join(HERE, "runner")


def child_main():
    """Chạy trong tiến trình con: nạp run.py, ghi đè đường dẫn, rồi gọi main()."""
    problem, source, root = sys.argv[2:5]
    sys.path.insert(0, RUNNER)
    spec = importlib.util.spec_from_file_location("nj_run", os.path.join(RUNNER, "run.py"))
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
    run.PROBLEM, run.SOURCE = problem, source
    run.BUILD = os.path.join(root, "build")
    run.BINARY = os.path.join(run.BUILD, "sol")
    run.WORK = os.path.join(root, "w")
    run.REF_DIR = os.path.join(root, "ref")
    run.REF_BINARY = os.path.join(run.REF_DIR, "ref")
    run.CUSTOM_DIR = os.path.join(root, "custom")
    run.SANDBOX_KW = {}
    run.kill_sandbox = lambda: None
    os.chown = lambda *a, **k: None
    run.main()


def local_judge(problem_dir, source_path, wall_timeout=300, genout=False, samples_only=False, custom=None, debug=False,
                fail_fast=False, only_tests=None):
    problem_dir = os.path.abspath(problem_dir)
    root = tempfile.mkdtemp(prefix="nj-local-")
    try:
        sub = os.path.join(root, "sub")
        os.makedirs(sub)
        shutil.copy(source_path, os.path.join(sub, "main.c"))
        env = dict(os.environ)
        if genout:
            env["NJ_GENOUT"] = "1"
        if samples_only:
            env["NJ_SAMPLES_ONLY"] = "1"
        if fail_fast:
            env["NJ_FAIL_FAST"] = "1"
        if only_tests:
            env["NJ_ONLY_TESTS"] = json.dumps(only_tests)
        try:
            p = subprocess.run([sys.executable, os.path.abspath(__file__), "--child", problem_dir,
                                os.path.join(sub, "main.c"), root], capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=wall_timeout, env=env)
        except subprocess.TimeoutExpired:
            return {"verdict": "TLE", "message": f"toàn bộ lượt chấm quá {wall_timeout}s", "tests": []}
        for line in reversed(p.stdout.splitlines()):
            if line.startswith("NJRESULT "):
                return json.loads(line[len("NJRESULT "):])
        return {"verdict": "IE", "message": (p.stdout + p.stderr)[-3000:], "tests": []}
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main():
    if sys.argv[1] == "--child":
        child_main()
        return 0
    judge.judge = local_judge
    cmd, rest = sys.argv[1], sys.argv[2:]
    jobs, repeat, dirs = 1, 1, []
    i = 0
    while i < len(rest):
        if rest[i] == "-j":
            jobs = int(rest[i + 1])
            i += 2
        elif rest[i] == "--repeat":
            repeat = int(rest[i + 1])
            i += 2
        else:
            dirs.append(rest[i])
            i += 1
    if cmd == "selftest":
        return 0 if judge.selftest([os.path.abspath(d) for d in dirs], jobs=jobs, repeat=repeat) else 1
    if cmd == "gentests":
        mod = judge.gentests(dirs[0])
        return 0 if judge.write_outputs(dirs[0], getattr(mod, "expected", None)) else 1
    if cmd == "run":
        src = dirs[1] if len(dirs) > 1 else os.path.join(dirs[0], "solution.c")
        judge.show(local_judge(dirs[0], src))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
