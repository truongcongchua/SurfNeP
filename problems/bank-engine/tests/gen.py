"""Sinh test cho bank-engine. Chạy: python judge/judge.py gentests problems/bank-engine
Oracle (expected) dựa trên judge/runner/suite_bank.py, viết độc lập với solution.c."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "judge", "runner"))
import suite_bank as O  # noqa: E402


def expected(data):
    text = data.decode("latin-1")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    m, conn = O.Model(), {}
    out = ["200 OK"]
    for ln in lines:
        resp, quit_ = m.run(conn, ln)
        out += resp
        if quit_:
            break
    return "\n".join(out) + "\n"


def lines_of(items):
    return "".join(x + "\n" for x in items)


def generate(rng):
    T = []
    T.append(("basic_example", lines_of(["LOGIN 1001 1111", "BALANCE", "TRANSFER 1002 1500000", "TRANSFER 1003 9000000", "HISTORY", "QUIT"])))
    T.append(("basic_not_logged_in", lines_of(["BALANCE", "HISTORY", "TRANSFER 1002 5", "TRANSFER 9999 5", "TRANSFER 1002 0", "QUIT"])))
    T.append(("basic_login_errors", lines_of(["LOGIN 1001 2222", "LOGIN 9999 1111", "LOGIN 1001", "LOGIN", "LOGIN 1001 1111 x", "BALANCE"])))
    T.append(("basic_recipient_balance", lines_of(["LOGIN 1001 1111", "TRANSFER 1004 700", "LOGIN 1004 4444", "BALANCE", "HISTORY"])))
    T.append(("basic_transfer_back_and_forth", lines_of(["LOGIN 1001 1111", "TRANSFER 1002 100", "LOGIN 1002 2222", "TRANSFER 1001 250", "BALANCE", "HISTORY", "LOGIN 1001 1111", "HISTORY"])))
    T.append(("basic_error_codes", lines_of(["LOGIN 1003 3333", "TRANSFER 1003 1", "TRANSFER 9999 1", "TRANSFER 1001 1000001", "TRANSFER 1001 x", "BALANCE x", "HELLO", ""])))
    T.append(("basic_history_empty", lines_of(["LOGIN 1005 5555", "HISTORY", "BALANCE"])))
    T.append(("basic_history_order", lines_of(["LOGIN 1001 1111", "TRANSFER 1002 1", "TRANSFER 1003 2", "TRANSFER 1004 3", "HISTORY"])))
    T.append(("basic_quit_stops", lines_of(["QUIT", "LOGIN 1001 1111", "BALANCE"])))
    T.append(("basic_quit_after_login", lines_of(["LOGIN 1001 1111", "QUIT", "BALANCE"])))
    T.append(("basic_relogin_switches_account", lines_of(["LOGIN 1001 1111", "BALANCE", "LOGIN 1002 2222", "BALANCE", "LOGIN 1001 9999", "BALANCE"])))
    # edge
    T.append(("edge_exact_balance", lines_of(["LOGIN 1005 5555", "TRANSFER 1001 200000", "BALANCE", "TRANSFER 1001 1", "HISTORY"])))
    T.append(("edge_one_over_balance", lines_of(["LOGIN 1005 5555", "TRANSFER 1001 200001", "BALANCE"])))
    T.append(("edge_zero_balance_account", lines_of(["LOGIN 1004 4444", "TRANSFER 1001 1", "BALANCE", "HISTORY"])))
    amts = ["1", "007", "000000001", "0000000001", "999999999", "1000000000", "0", "00", "000000000", "-5", "-0", "+5", "1x", "x1", "1.0", "1e3",
            "0x10", "5000000", "5000001", "1 2"]
    T.append(("edge_amounts", "LOGIN 1001 1111\n" + "".join(f"TRANSFER 1002 {a}\n" for a in amts) + "BALANCE\nHISTORY\n"))
    T.append(("edge_accounts", "LOGIN 1001 1111\n" + "".join(f"TRANSFER {a} 1\n" for a in ["1002", "10", "100", "10011", "1006", "0", "", "abcd", "1001", "01002", "1002x", " 1003"])))
    T.append(("edge_pin_variants", lines_of(["LOGIN 1001 11111", "LOGIN 1001 111", "LOGIN 1001 1112", "LOGIN 1001 0000", "LOGIN 100 1111", "LOGIN 10011 1111", "LOGIN 1001 1111", "BALANCE"])))
    T.append(("edge_history_exactly_10", lines_of(["LOGIN 1001 1111"] + [f"TRANSFER 100{2 + i % 4} {i + 1}" for i in range(10)] + ["HISTORY"])))
    T.append(("edge_history_11_evicts_oldest", lines_of(["LOGIN 1001 1111"] + [f"TRANSFER 100{2 + i % 4} {i + 1}" for i in range(11)] + ["HISTORY"])))
    T.append(("edge_history_25_ring", lines_of(["LOGIN 1001 1111"] + [f"TRANSFER 100{2 + i % 4} {i + 1}" for i in range(25)] + ["HISTORY", "LOGIN 1002 2222", "HISTORY", "LOGIN 1004 4444", "HISTORY"])))
    T.append(("edge_history_mixed_in_out", lines_of(["LOGIN 1001 1111", "TRANSFER 1002 5", "LOGIN 1002 2222", "TRANSFER 1001 7", "TRANSFER 1003 2", "LOGIN 1003 3333", "TRANSFER 1002 1", "LOGIN 1002 2222", "HISTORY"])))
    T.append(("edge_failed_transfer_not_logged", lines_of(["LOGIN 1001 1111", "TRANSFER 1002 5000001", "TRANSFER 1001 5", "TRANSFER 9999 5", "TRANSFER 1002 x", "HISTORY", "BALANCE"])))
    T.append(("edge_check_order_400_first", lines_of(["TRANSFER 9999 x", "TRANSFER 1001 x", "TRANSFER 9999 0", "LOGIN 1001 1111", "TRANSFER 1001 0", "TRANSFER 9999 abc"])))
    T.append(("edge_check_order_401_404", lines_of(["TRANSFER 9999 5", "TRANSFER 1002 5", "LOGIN 1001 1111", "TRANSFER 9999 5"])))
    T.append(("edge_check_order_same_before_funds", lines_of(["LOGIN 1004 4444", "TRANSFER 1004 5", "TRANSFER 1004 999999999"])))
    T.append(("edge_check_order_404_before_funds", lines_of(["LOGIN 1004 4444", "TRANSFER 9999 5", "TRANSFER 1001 5"])))
    T.append(("edge_token_counts", lines_of(["LOGIN", "LOGIN 1001", "LOGIN 1001 1111", "BALANCE", "BALANCE 1", "HISTORY", "HISTORY 1", "TRANSFER", "TRANSFER 1002", "TRANSFER 1002 1", "TRANSFER 1002 1 1", "QUIT x", "QUIT"])))
    T.append(("edge_command_case", lines_of(["login 1001 1111", "Login 1001 1111", "LOGIN 1001 1111", "balance", "Balance", "BALANCE", "history", "HISTORY", "transfer 1002 1", "quit", "Quit"])))
    T.append(("edge_unknown_commands", lines_of(["HELLO", "HELP", "BALANCEX", "LOGINN 1001 1111", "TRANSFERR 1002 5", "WITHDRAW 5", "LOGOUT", "PING", "x", "1", "?"])))
    T.append(("edge_empty_input", ""))
    T.append(("edge_only_blank_lines", "\n\n\r\n\r\n\n"))
    T.append(("edge_blank_line_is_400", lines_of(["LOGIN 1001 1111", "", "BALANCE", "", "QUIT"])))
    T.append(("edge_no_final_newline", "LOGIN 1001 1111\nBALANCE"))
    T.append(("edge_no_final_newline_quit", "LOGIN 1001 1111\nQUIT"))
    # stream: định dạng dòng
    T.append(("stream_crlf", "LOGIN 1001 1111\r\nBALANCE\r\nTRANSFER 1002 5\r\nHISTORY\r\nQUIT\r\n"))
    T.append(("stream_crlf_errors", "LOGIN 1001 1111\r\nTRANSFER 1002 5\r\r\nTRANSFER 1002 x\r\n\r\nQUIT\r\r\n"))
    T.append(("stream_cr_only_line", "\r\n\r\r\n\rLOGIN 1001 1111\nBALANCE\n"))
    # robust
    T.append(("robust_many_tokens", lines_of(["LOGIN 1001 1111", "BALANCE " + " ".join(["x"] * 40), "TRANSFER " + " ".join(["1002"] * 40), " ".join(["x"] * 1000), "QUIT " + " ".join(["x"] * 40), "BALANCE"])))
    T.append(("robust_long_lines", "LOGIN 1001 1111\nTRANSFER " + "1" * 3900 + " 1\nTRANSFER 1002 " + "9" * 3900 + "\n" + "x" * 3990 + "\nBALANCE\n"))
    T.append(("robust_binary_bytes", lines_of(["LOGIN 1001 1111", "TRANSFER 100\xe9 1", "TRANSFER 1002 \xff", "\x01BALANCE", "BALANCE\x7f", "\xc3\xa9", "BALANCE"])))
    # stress
    for k in range(6):
        lines = [O.random_line(rng) + rng.choice(["", "", "", "\r"]) for _ in range(400)]
        T.append((f"stress_random_{k}", "\n".join(lines) + "\n"))
    lines = ["LOGIN 1001 1111"]
    for _ in range(3000):
        lines.append(rng.choice(["BALANCE", "HISTORY", "TRANSFER 1002 1", "TRANSFER 1003 7", "TRANSFER 1004 100", "TRANSFER 1005 3000",
                                 "LOGIN 100%d %d" % ((k := rng.randint(1, 5)), k * 1111)]))
    T.append(("stress_long_session", "\n".join(lines) + "\n"))
    return [(n, d.encode("latin-1")) for n, d in T]
