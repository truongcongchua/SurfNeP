"""Sinh test cho order-engine. Chạy: python judge/judge.py gentests problems/order-engine
Oracle (expected) viết độc lập với solution.c, dựa trên judge/runner/suite_order.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "judge", "runner"))
import suite_order as O  # noqa: E402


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
    T.append(("basic_all_commands", lines_of(["LOGIN user01", "LIST", "ORDER P01 2", "ORDER P02 3", "LIST", "QUIT"])))
    T.append(("basic_not_logged_in", lines_of(["LIST", "ORDER P01 1", "ORDER P99 1", "ORDER P01 0", "QUIT"])))
    T.append(("basic_error_codes", lines_of(["LOGIN user05", "ORDER P09 1", "ORDER P03 6", "ORDER P03 1x", "HELLO",
                                             "LIST x", "ORDER P01", "LOGIN", "QUIT"])))
    T.append(("basic_order_totals", lines_of(["LOGIN user02", "ORDER P01 1", "ORDER P02 1", "ORDER P03 1", "ORDER P01 4",
                                              "ORDER P02 19", "ORDER P03 4", "LIST"])))
    T.append(("basic_check_order_401_404", lines_of(["ORDER P99 1", "ORDER p01 1", "ORDER P01 abc", "ORDER P99 0",
                                                     "LOGIN user01", "ORDER P99 1", "ORDER P99 abc"])))
    T.append(("basic_quit_stops", lines_of(["QUIT", "LOGIN user01", "LIST"])))
    T.append(("basic_quit_after_login", lines_of(["LOGIN user01", "QUIT", "LIST", "ORDER P01 1"])))
    T.append(("basic_quit_args", lines_of(["QUIT now", "QUIT 1", "QUIT", "LIST"])))
    T.append(("basic_relogin", lines_of(["LOGIN user01", "LOGIN user02", "LIST", "LOGIN nobody", "ORDER P01 1"])))
    T.append(("basic_failed_login_keeps_state", lines_of(["LOGIN user01", "LOGIN admin", "LIST", "LOGIN user33",
                                                          "ORDER P01 1"])))
    T.append(("basic_failed_login_when_out", lines_of(["LOGIN admin", "LIST", "LOGIN user00", "ORDER P01 1"])))
    users = ["user01", "user09", "user10", "user19", "user20", "user29", "user30", "user31", "user32", "user00", "user33",
             "user99", "user1", "user001", "user", "User01", "USER01", "user0a", "usera1", "user-1", "user+1", "user 1",
             "xuser01", "user01x", "user011", "user32x", "user0:", "user1;", "user2*", "", "u", "user1 ", "usér01", "user0\xb2"]
    T.append(("edge_users", "".join(f"LOGIN {u}\nLIST\n" for u in users)))
    T.append(("edge_all_32_users", "".join(f"LOGIN user{i:02d}\n" for i in range(1, 33))))
    qtys = ["1", "2", "5", "6", "10", "11", "20", "21", "0", "00", "000000000", "01", "05", "006", "000000005",
            "999999999", "1000000000", "0000000001", "00000000001", "-1", "-0", "+1", "1x", "x1", "1 x", "1.0", "1e1",
            "0x5", "", "٣", "5\xb2"]
    T.append(("edge_qty_p01", "LOGIN user01\n" + "".join(f"ORDER P01 {q}\n" for q in qtys) + "LIST\n"))
    T.append(("edge_qty_fresh_stock_p03", "".join(f"LOGIN user01\nORDER P03 {q}\nLIST\n" for q in ["5", "6", "4", "01"])))
    T.append(("edge_exact_stock_then_empty", lines_of(["LOGIN user01", "ORDER P03 5", "ORDER P03 1", "ORDER P03 0",
                                                       "ORDER P03 5", "LIST", "ORDER P01 10", "ORDER P01 1", "LIST",
                                                       "ORDER P02 20", "ORDER P02 1", "LIST"])))
    T.append(("edge_big_qty_not_overflow", lines_of(["LOGIN user01", "ORDER P03 999999999", "ORDER P03 100000000",
                                                     "ORDER P01 2147483647", "ORDER P01 4294967296", "ORDER P03 5",
                                                     "ORDER P02 99999999999999999999"])))
    T.append(("edge_failed_order_keeps_stock", lines_of(["LOGIN user01", "ORDER P01 11", "ORDER P01 x", "ORDER P09 1",
                                                         "ORDER P01 0", "LIST", "ORDER P01 10", "LIST"])))
    pids = ["P01", "P02", "P03", "P04", "P00", "P1", "P010", "p01", "p02", "PO1", "P01 ", "p", "P", "", "01", "P-1",
            "P01x", "xP01"]
    T.append(("edge_product_ids", "LOGIN user01\n" + "".join(f"ORDER {p} 1\n" for p in pids)))
    T.append(("edge_token_counts", lines_of(["LOGIN", "LOGIN user01", "LOGIN user01 x", "LOGIN user01 x y", "LIST", "LIST x",
                                             "LIST x y", "ORDER", "ORDER P01", "ORDER P01 1", "ORDER P01 1 1",
                                             "ORDER P01 1 1 1", "ORDER P01 1 1 1 1", "QUIT x", "QUIT x y"])))
    T.append(("edge_command_case", lines_of(["login user01", "Login user01", "LOGIN user01", "list", "List", "LIST",
                                             "order P01 1", "Order P01 1", "ORDER P01 1", "quit", "Quit"])))
    T.append(("edge_unknown_commands", lines_of(["HELLO", "HELP", "LISTX", "LISTT", "LOGINN user01", "ORDERR P01 1",
                                                 "QUITT", "BUY P01 1", "LOGOUT", "PING", "x", "1", "?", "ORDER-P01-1"])))
    T.append(("edge_empty_input", ""))
    T.append(("edge_only_blank_lines", "\n\n\r\n\r\n\n"))
    T.append(("edge_blank_line_is_400", lines_of(["LOGIN user01", "", "LIST", "", "QUIT"])))
    T.append(("edge_no_final_newline", "LOGIN user01\nLIST"))
    T.append(("edge_no_final_newline_quit", "LOGIN user01\nQUIT"))
    T.append(("edge_no_final_newline_order", "LOGIN user01\nORDER P01 3"))
    T.append(("edge_single_line_list", "LIST\n"))
    T.append(("stream_crlf", "LOGIN user01\r\nLIST\r\nORDER P02 2\r\nQUIT\r\nLIST\r\n"))
    T.append(("stream_crlf_errors", "LOGIN user01\r\nORDER P01 1\r\r\nORDER P01 x\r\n\r\nQUIT\r\r\n"))
    T.append(("stream_cr_only_line", "\r\n\r\r\n\rLOGIN user01\nLIST\n"))
    T.append(("robust_extra_spaces_tabs", lines_of(["LOGIN user01", "ORDER P01 1\t", "\tLIST", "LIST\t", "ORDER\tP01 1",
                                                    "ORDER P01\t1", "login\tuser01", " ", "\t"])))
    T.append(("robust_many_tokens", lines_of(["LOGIN user01", "LIST " + " ".join(["x"] * 40), "ORDER " + " ".join(["P01"] * 40),
                                              " ".join(["x"] * 1000), "QUIT " + " ".join(["x"] * 40), "LIST"])))
    T.append(("robust_long_lines", "LOGIN user01\nORDER " + "P" * 3900 + " 1\nORDER P01 " + "9" * 3900 + "\n"
              + "x" * 3990 + "\nLIST\n"))
    T.append(("robust_binary_bytes", lines_of(["LOGIN user01", "ORDER P0\xe9 1", "ORDER P01 \xff", "\x01LIST", "LIST\x7f",
                                               "\xc3\xa9", "\x1b[31mLOGIN user01", "ORDER P01 1\x0b", "LIST"])))
    for k in range(6):
        lines = [O.random_line(rng) + rng.choice(["", "", "", "\r"]) for _ in range(400)]
        T.append((f"stress_random_{k}", "\n".join(lines) + "\n"))
    # phiên dài, chỉ gồm lệnh gần đúng để kho cạn dần và LIST thay đổi liên tục
    lines = ["LOGIN user07"]
    for _ in range(3000):
        lines.append(rng.choice(["LIST", "ORDER P01 1", "ORDER P02 1", "ORDER P03 1", "ORDER P01 2", "ORDER P02 3",
                                 "LOGIN user%02d" % rng.randint(1, 32)]))
    T.append(("stress_long_session", "\n".join(lines) + "\n"))
    big = [O.random_line(rng) for _ in range(40000)]
    big = [x for x in big if x != "QUIT"]
    T.append(("stress_big_input", "\n".join(big) + "\n"))
    return [(n, b"".join(c.encode("latin-1") if ord(c) < 256 else c.encode("utf-8") for c in d)) for n, d in T]
