"""Sinh problems/proj-*/solution.c (các bài server của plan "Dự án") từ nguồn chung judge/proj/mini_server.c.

    python judge/proj/build_solutions.py [id ...]

Nguồn chung có các khối  //#if TÍNH_NĂNG ... //#else ... //#endif  (điều kiện: A, !A, A|B, A&B).
Mỗi bài chọn một tập tính năng; khối không được chọn bị bỏ. Lời giải của bài sau là lời giải của bài trước cộng thêm tính năng.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))

LOG = {"LOG"}
AUTH = LOG | {"AUTH"}
SEARCH = AUTH | {"SEARCH"}
HOLD = SEARCH | {"HOLD"}
NOTIFY = HOLD | {"NOTIFY"}
HTTP = HOLD | {"HTTP"}
IPN = HTTP | {"SIGN", "IPN_ONLY"}
FULL = NOTIFY | {"HTTP", "SIGN"}

FEATURES = {
    "proj-hello-server": set(),
    "proj-log-server": LOG,
    "proj-auth-session": AUTH,
    "proj-search": SEARCH,
    "proj-seat-hold": HOLD,
    "proj-notify": NOTIFY,
    "proj-http-listener": HTTP,
    "proj-ipn": IPN,
    "proj-mini-server": FULL,
}

DIRECTIVE = re.compile(r"^\s*//#(if|else|endif)\b\s*(.*)$")


def holds(expr, feats):
    ok = True
    for term in expr.split("&"):
        alt = False
        for name in term.split("|"):
            name = name.strip()
            alt = alt or ((name[1:] not in feats) if name.startswith("!") else (name in feats))
        ok = ok and alt
    return ok


EMBED = re.compile(r"^\s*//#embed\s+(\S+)\s*$")


def render(text, feats):
    out, stack = [], []   # stack: (cha đang bật, nhánh hiện tại đang bật)
    for raw in text.split("\n"):
        m = DIRECTIVE.match(raw)
        if m is None:
            e = EMBED.match(raw)
            if e is not None:
                if all(on for _, on in stack):
                    out.append(open(os.path.join(HERE, e.group(1)), encoding="utf-8").read())
                continue
            if all(on for _, on in stack):
                out.append(raw)
            continue
        kind, expr = m.groups()
        if kind == "if":
            stack.append((True, holds(expr, feats)))
        elif kind == "else":
            parent, on = stack.pop()
            stack.append((parent, not on))
        else:
            stack.pop()
    assert not stack, "thiếu //#endif"
    return "\n".join(out)


def main():
    src = open(os.path.join(HERE, "mini_server.c"), encoding="utf-8").read()
    ids = sys.argv[1:] or list(FEATURES)
    for pid in ids:
        text = render(src, FEATURES[pid])
        text = re.sub(r"\n{3,}", "\n\n", text)
        header = "// Lời giải mẫu %s — sinh từ judge/proj/mini_server.c (tính năng: %s)\n" % (pid, ", ".join(sorted(FEATURES[pid])) or "lõi")
        path = os.path.join(ROOT, "problems", pid, "solution.c")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(header + text)
        print("ghi", path)


if __name__ == "__main__":
    main()
