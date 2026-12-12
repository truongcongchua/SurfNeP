"""Sinh test cho proj-log-redact. Chạy: python judge/judge.py gentests problems/proj-log-redact
Oracle độc lập viết lại theo docs/protocol.md mục 11 (làm việc trên bytes, so tên lệnh không phân biệt hoa thường kiểu ASCII)."""
COMMAND_NAME_SIZE = 16
LOG_REDACTED_SIZE = 8192

REQ_RULES = {(b"register", 4), (b"login", 3), (b"resume", 2)}
RESP_RULES = {(b"login", 7), (b"resume", 7), (b"pay", 4), (b"ticket", 7)}


def H(b):
    return b.hex() if b else "."


def U(h):
    return b"" if h == "." else bytes.fromhex(h)


def show(b):
    out = []
    for c in b:
        if c == 10:
            out.append("\\n")
        elif c == 13:
            out.append("\\r")
        elif c < 32 or c > 126:
            out.append("\\x%02x" % c)
        else:
            out.append(chr(c))
    return "".join(out)


def is_hex(c):
    return chr(c) in "0123456789abcdefABCDEF"


def extract(line, size):
    out, pos = bytearray(), 0
    while pos < len(line) and line[pos] != 0x7C and len(out) + 1 < size:
        c = line[pos]
        if c == 0x25 and pos + 2 < len(line) + 0 and is_hex(line[pos + 1]) and is_hex(line[pos + 2]):
            v = int(line[pos + 1:pos + 3].decode(), 16)
            if v == 0:
                break
            c = v
            pos += 2
        out.append(c)
        pos += 1
    return bytes(out)


def sensitive(command, resp, ok, index):
    if resp and not ok:
        return False
    cmd = command.lower()
    if not resp and cmd == b"book":
        return index >= 9 and (index - 9) % 5 == 0
    rules = RESP_RULES if resp else REQ_RULES
    return (cmd, index) in rules


def redact(command, resp, line, size):
    parts = line.split(b"|")
    ok = resp and len(parts) >= 3 and parts[2] == b"100"
    out = []
    for i, f in enumerate(parts):
        out.append(b"***" if f and sensitive(command, resp, ok, i) else f)
    res = b"|".join(out)
    if len(res) + 1 > size:
        res = (command + b"|***")[:max(size - 1, 0)]
    return res


def expected(data):
    out = []
    for raw in data.decode().split("\n"):
        t = raw.split()
        if not t:
            continue
        if t[0] == "RED":
            out.append("RED " + show(redact(U(t[3]), t[2] != "0", U(t[4]), int(t[1]))))
        elif t[0] == "CMD":
            out.append("CMD " + show(extract(U(t[2]), int(t[1]))))
        elif t[0] == "PIPE":
            req = U(t[1])
            cmd = extract(req, COMMAND_NAME_SIZE)
            out.append("PIPE cmd=" + show(cmd))
            out.append("REQ " + show(redact(cmd, False, req, LOG_REDACTED_SIZE)))
            if len(t) == 3:
                out.append("RES " + show(redact(cmd, True, U(t[2]), LOG_REDACTED_SIZE)))
    return "\n".join(out) + "\n"


def case(*lines):
    return ("\n".join(lines) + "\n").encode()


def R(cmd, resp, line, size=8192):
    return "RED %d %d %s %s" % (size, 1 if resp else 0, H(cmd), H(line))


def C(line, size=16):
    return "CMD %d %s" % (size, H(line))


def P(req, res=None):
    return "PIPE " + H(req) + ("" if res is None else " " + H(res))


TOKEN = b"0123456789abcdef0123456789abcdef"
LINK = b"https://sandbox.vnpayment.vn/paymentv2/vpcpay.html?vnp_Amount=250000000&vnp_SecureHash=abc123"


def book(n, docs=None):
    parts = [b"BOOK", b"4", b"ECONOMY", b"a@b.vn", b"VN123", b"-", b"%d" % n]
    for k in range(n):
        doc = docs[k] if docs else b"0123456789%02d" % k
        parts += [b"Nguyen %d" % k, b"1990-01-0%d" % (k % 9 + 1), doc, b"M", b"090000000%d" % k]
    return b"|".join(parts)


def generate(rng):
    T = []
    T.append(("basic_requests_masked", case(
        P(b"REGISTER|1|hien01|h@x.vn|MatKhau123"), P(b"LOGIN|2|hien01|MatKhau123"), P(b"RESUME|3|" + TOKEN),
        P(book(1)), P(b"PING|9"))))
    T.append(("basic_responses_masked", case(
        P(b"LOGIN|2|hien01|pw", b"RES|2|100|OK|7|hien01|0|" + TOKEN), P(b"RESUME|3|" + TOKEN, b"RES|3|100|OK|7|hien01|0|" + TOKEN),
        P(b"PAY|4|ORD1", b"RES|4|100|OK|" + LINK + b"|900"), P(b"TICKET|5|T1", b"RES|5|100|OK|a|b|c|0123456789012|d"))))
    T.append(("basic_nothing_to_mask", case(P(b"PING|1", b"RES|1|100|OK"), P(b"SEARCH|2|HAN|SGN|2026-12-20|1", b"RES|2|101|3"),
                                            P(b"LOGOUT|3", b"RES|3|100|OK"))))
    T.append(("basic_error_responses_not_masked", case(
        P(b"LOGIN|2|u|pw", b"RES|2|203|Sai tai khoan|a|b|c|d|e"), P(b"PAY|2|O", b"RES|2|223|Khong co don|x|y"))))
    T.append(("edge_command_case_insensitive", case(
        R(b"login", False, b"login|1|u|pw"), R(b"LoGiN", False, b"LoGiN|1|u|pw"), R(b"register", False, b"register|1|u|e|pw"),
        R(b"ReSuMe", False, b"ReSuMe|1|tok"), R(b"book", False, book(1).replace(b"BOOK", b"book")),
        R(b"pay", True, b"RES|1|100|OK|link"), R(b"Ticket", True, b"RES|1|100|OK|1|2|3|doc"))))
    T.append(("edge_percent_encoded_command", case(
        P(b"LOG%49N|3|hien|pw", b"RES|3|100|OK|1|2|3|tok"), P(b"%4cogin|3|hien|pw"), P(b"REG%49STER|1|u|e|pw"), P(b"%42OOK|1|x|y|z|-|1|n|d|doc|g|p"),
          P(b"LOGIN%00XX|3|hien|pw"), P(b"%00LOGIN|3|hien|pw"), P(b"LOG%7CIN|3|hien|pw"))))
    T.append(("edge_extract_cases", case(
        C(b"LOGIN|1|x"), C(b"PING"), C(b""), C(b"|abc"), C(b"LOGIN|"), C(b"%4C%4F%47%49%4E"), C(b"%4c%4f%47"), C(b"%7C"), C(b"a%7Cb"),
        C(b"a%0Ab"), C(b"a%25b"), C(b"a%2541"), C(b"%"), C(b"%4"), C(b"%4G"), C(b"a%G4b"), C(b"LOGIN%"), C(b"LOGIN%4"))))
    T.append(("edge_extract_percent00", case(C(b"%00"), C(b"AB%00CD"), C(b"%00%41"), C(b"A%000"), C(b"AB%01CD"))))
    T.append(("edge_extract_cut", case(*[C(b"LOGIN|1", n) for n in range(1, 8)] + [C(b"ab%41", n) for n in range(1, 7)] + [C(b"%41%42%43", n) for n in range(1, 6)])))
    T.append(("edge_empty_fields_not_masked", case(
        R(b"LOGIN", False, b"LOGIN|2|hien|"), R(b"LOGIN", False, b"LOGIN|2||pw"), R(b"REGISTER", False, b"REGISTER|1|u|e|"),
        R(b"RESUME", False, b"RESUME|1|"), R(b"BOOK", False, book(2, [b"", b"123"])), R(b"LOGIN", True, b"RES|1|100|OK|1|2|3||x"))))
    T.append(("edge_too_few_fields", case(
        R(b"LOGIN", False, b"LOGIN"), R(b"LOGIN", False, b"LOGIN|2|hien"), R(b"LOGIN", False, b""), R(b"REGISTER", False, b"REGISTER|1|u|e"),
        R(b"RESUME", False, b"RESUME|1"), R(b"LOGIN", True, b"RES|1|100|OK|1|2|3"), R(b"PAY", True, b"RES|1|100|OK"), R(b"BOOK", False, b"BOOK|1|ECONOMY|a|b|c|1|n|d"))))
    T.append(("edge_extra_fields_only_one_masked", case(
        R(b"LOGIN", False, b"LOGIN|2|hien|pw|pw2|pw3|pw4|pw5|pw6"), R(b"REGISTER", False, b"REGISTER|1|u|e|pw|x|y|z"),
        R(b"LOGIN", True, b"RES|1|100|OK|1|2|3|tok|tok2|tok3"))))
    T.append(("edge_only_code_100_masked", case(
        R(b"LOGIN", True, b"RES|1|100|OK|a|b|c|tok"), R(b"LOGIN", True, b"RES|1|1000|OK|a|b|c|tok"), R(b"LOGIN", True, b"RES|1|10|OK|a|b|c|tok"),
        R(b"LOGIN", True, b"RES|1|101|OK|a|b|c|tok"), R(b"LOGIN", True, b"RES|1||OK|a|b|c|tok"), R(b"LOGIN", True, b"RES|1|0100|OK|a|b|c|tok"),
        R(b"LOGIN", True, b"RES|1|100 |OK|a|b|c|tok"), R(b"LOGIN", True, b"RES|1|200|OK|a|b|c|tok"))))
    T.append(("edge_response_shape_requires_third_field", case(
        R(b"LOGIN", True, b"RES|1|100"), R(b"LOGIN", True, b"RES|1"), R(b"LOGIN", True, b"RES"), R(b"LOGIN", True, b"RES|100|a|b|c|d|e|f|tok"),
        R(b"LOGIN", True, b"X|1|100|a|b|c|d|tok"), R(b"PAY", True, b"RES||100|OK|link"), R(b"PAY", True, b"RES|1|100|OK|link"))))
    T.append(("edge_rules_do_not_cross", case(
        R(b"LOGIN", True, b"LOGIN|2|hien|pw"), R(b"LOGIN", False, b"RES|1|100|OK|1|2|3|tok"), R(b"PAY", False, b"RES|1|100|OK|link"),
        R(b"TICKET", False, b"RES|1|100|a|b|c|d|doc"), R(b"BOOK", True, book(2)), R(b"REGISTER", True, b"RES|1|100|OK|pw|a|b|c"),
        R(b"RESUME", True, b"RESUME|1|tok"), R(b"PAY", True, b"PAY|1|a|b|c"))))
    T.append(("edge_response_rules_per_command", case(
        R(b"RESUME", True, b"RES|1|100|a|b|c|d|tok"), R(b"TICKET", True, b"RES|1|100|a|b|c|d|doc"), R(b"PAY", True, b"RES|1|100|a|link|c|d|e"),
        R(b"PAY", True, b"RES|1|100|a|b|c|d|tok"), R(b"PING", True, b"RES|1|100|a|b|c|d|tok"), R(b"", True, b"RES|1|100|a|b|c|d|tok"))))
    T.append(("edge_book_passenger_fields", case(*[R(b"BOOK", False, book(n)) for n in range(0, 6)])))
    T.append(("edge_book_only_document_fields", case(
        R(b"BOOK", False, b"|".join(b"f%d" % i for i in range(30))), R(b"BOOK", False, b"|".join(b"f%d" % i for i in range(9))),
        R(b"BOOK", False, b"|".join(b"f%d" % i for i in range(10))), R(b"BOOK", False, b"|".join(b"f%d" % i for i in range(8))))))
    T.append(("edge_out_size_boundaries", case(*[R(b"LOGIN", False, b"LOGIN|1|u|pw", n) for n in range(1, 17)])))
    T.append(("edge_out_size_fallback_text", case(
        R(b"LOGIN", False, b"LOGIN|1|hien|secretpassword", 12), R(b"LOGIN", False, b"LOGIN|1|hien|secretpassword", 10), R(b"LOGIN", False, b"LOGIN|1|hien|secretpassword", 9),
        R(b"LOGIN", False, b"LOGIN|1|hien|secretpassword", 6), R(b"LOGIN", False, b"LOGIN|1|hien|secretpassword", 1), R(b"", False, b"x|y|z", 3),
        R(b"PING", False, b"PING|1|an|ordinary|line|that|is|long", 20))))
    T.append(("edge_masked_growth_needs_room", case(
        R(b"LOGIN", False, b"LOGIN|1|u|p", 13), R(b"LOGIN", False, b"LOGIN|1|u|p", 14), R(b"LOGIN", False, b"LOGIN|1|u|p", 15),
        R(b"RESUME", False, b"RESUME|1|t", 14), R(b"RESUME", False, b"RESUME|1|t", 15))))
    T.append(("edge_lf_and_control_bytes_kept", case(
        R(b"PING", False, b"PING|1\n"), R(b"LOGIN", False, b"LOGIN|1|u|pw\n"), R(b"LOGIN", False, b"LOGIN|1|u\n|pw"),
        R(b"PING", False, b"PING|\x01\x02|\x7f"), R(b"LOGIN", False, b"LOGIN|1|u|pw\r\n"))))
    T.append(("edge_encoded_fields_pass_through", case(
        R(b"LOGIN", False, b"LOGIN|1|u%7Cx|p%7Cw"), R(b"LOGIN", False, b"LOGIN|1|%0A|%"), R(b"PING", False, b"PING|%7C|%7C"))))
    big = book(300, [b"x"] * 300)
    T.append(("edge_max_line_length", case(
        P(big[:4095]), R(b"BOOK", False, big[:4095]), R(b"BOOK", False, big[:4095], 4096), R(b"BOOK", False, big[:4095], 4500),
        R(b"BOOK", False, big[:4095], 5000))))
    T.append(("edge_utf8_untouched", case(
        R(b"LOGIN", False, "LOGIN|1|Hà Nội|mậtkhẩu".encode()), R(b"PING", False, "PING|Đà Nẵng".encode()), P("LOGIN|1|u|ké".encode()))))
    cmds = [b"REGISTER", b"LOGIN", b"RESUME", b"BOOK", b"PAY", b"TICKET", b"SEARCH", b"PING", b"X", b""]
    alphabet = b"abcXYZ019 %|\n\xc3\xa9"
    for k in range(6):
        lines = []
        for _ in range(60):
            cmd = rng.choice(cmds)
            if rng.random() < 0.5:
                cmd = bytes(c ^ 0x20 if chr(c).isalpha() and rng.random() < 0.5 else c for c in cmd)
            n = rng.randint(1, 14)
            parts = [cmd] + [bytes(rng.choice(alphabet) for _ in range(rng.randint(0, 6))).replace(b"|", b"") for _ in range(n)]
            if rng.random() < 0.5:
                parts[2:3] = [b"100"] if len(parts) > 2 else parts[2:3]
            line = b"|".join(parts)
            lines.append(R(cmd, rng.random() < 0.5, line, rng.choice([8192, 8192, 8192, 20, 40, 64, 5, 1])))
        T.append(("robust_random_%d" % k, case(*lines)))
    lines = []
    for _ in range(400):
        cmd = rng.choice(cmds)
        parts = [cmd, b"%d" % rng.randint(1, 99)] + [bytes(rng.choice(alphabet) for _ in range(rng.randint(0, 20))).replace(b"|", b"") for _ in range(rng.randint(0, 25))]
        resp = rng.random() < 0.5
        if resp:
            parts[0:3] = [b"RES", parts[1], b"100"]
        line = b"|".join(parts)
        lines.append(P(line, b"RES|1|100|OK|" + line) if rng.random() < 0.5 else R(cmd, resp, line, rng.choice([8192, 120, 60])))
    T.append(("stress_many_lines", case(*lines)))
    return T
