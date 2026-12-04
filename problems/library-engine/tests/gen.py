"""Sinh test cho library-engine. Chạy: python judge/judge.py gentests problems/library-engine
Oracle (expected) dựa trên judge/runner/suite_library.py, viết độc lập với solution.c."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "judge", "runner"))
import suite_library as O  # noqa: E402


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
    T.append(("basic_example", lines_of(["SEARCH lap", "LOGIN sv01", "BORROW B02", "BORROW B02", "MYBOOKS", "QUIT"])))
    T.append(("basic_not_logged_in", lines_of(["BORROW B01", "RETURN B01", "MYBOOKS", "BORROW B99", "QUIT"])))
    T.append(("basic_search_variants", lines_of(["SEARCH lap", "SEARCH LAP", "SEARCH Mang", "SEARCH du_lieu", "SEARCH _", "SEARCH trinh_C", "SEARCH xyz", "SEARCH c", "SEARCH Lap_trinh_mang"])))
    T.append(("basic_borrow_return", lines_of(["LOGIN sv02", "BORROW B01", "BORROW B03", "MYBOOKS", "RETURN B01", "MYBOOKS", "RETURN B01", "SEARCH lap"])))
    T.append(("basic_limit_three", lines_of(["LOGIN sv03", "BORROW B01", "BORROW B03", "BORROW B05", "BORROW B02", "MYBOOKS", "RETURN B03", "BORROW B02", "MYBOOKS"])))
    T.append(("basic_not_available", lines_of(["LOGIN sv01", "BORROW B02", "LOGIN sv02", "BORROW B02", "SEARCH mang", "LOGIN sv01", "RETURN B02", "LOGIN sv02", "BORROW B02"])))
    T.append(("basic_login_errors", lines_of(["LOGIN sv00", "LOGIN sv33", "LOGIN SV01", "LOGIN sv1", "LOGIN sv001", "LOGIN sv011", "LOGIN sv101", "LOGIN sv32x", "LOGIN sv3", "LOGIN", "LOGIN sv01 x", "LOGIN sv32", "MYBOOKS"])))
    T.append(("basic_error_codes", lines_of(["LOGIN sv01", "BORROW B07", "BORROW b01", "BORROW B1", "BORROW B0", "BORROW B", "RETURN B0", "BORROW B011", "RETURN B02", "RETURN B99", "BORROW B01", "BORROW B01", "HELLO", ""])))
    T.append(("basic_return_middle_keeps_order", lines_of(["LOGIN sv04", "BORROW B01", "BORROW B03", "BORROW B05", "RETURN B03", "MYBOOKS", "BORROW B06", "MYBOOKS", "RETURN B01", "MYBOOKS"])))
    T.append(("basic_loans_belong_to_reader", lines_of(["LOGIN sv01", "BORROW B01", "LOGIN sv02", "MYBOOKS", "BORROW B03", "LOGIN sv01", "MYBOOKS", "LOGIN sv02", "MYBOOKS"])))
    T.append(("basic_quit_stops", lines_of(["QUIT", "LOGIN sv01", "MYBOOKS"])))
    T.append(("basic_failed_login_keeps_user", lines_of(["LOGIN sv01", "LOGIN nobody", "BORROW B01", "MYBOOKS"])))
    # edge: thứ tự kiểm tra lỗi
    T.append(("edge_limit_before_not_available", lines_of(["LOGIN sv05", "BORROW B02", "BORROW B04", "BORROW B06", "LOGIN sv06", "BORROW B01", "BORROW B03", "BORROW B05", "BORROW B02"])))
    T.append(("edge_already_before_limit", lines_of(["LOGIN sv07", "BORROW B01", "BORROW B03", "BORROW B05", "BORROW B01", "BORROW B03"])))
    T.append(("edge_already_before_not_available", lines_of(["LOGIN sv08", "BORROW B02", "BORROW B02"])))
    T.append(("edge_not_borrowed_vs_not_found", lines_of(["LOGIN sv09", "RETURN B01", "RETURN B99", "RETURN b01", "BORROW B01", "RETURN B01", "RETURN B01"])))
    T.append(("edge_login_before_book_check", lines_of(["BORROW B99", "RETURN B99", "LOGIN sv01", "BORROW B99", "RETURN B99"])))
    T.append(("edge_token_counts", lines_of(["LOGIN", "LOGIN sv01", "SEARCH", "SEARCH a b", "SEARCH lap", "BORROW", "BORROW B01 B02", "RETURN", "RETURN B01 x", "MYBOOKS x", "QUIT x", "MYBOOKS", "QUIT"])))
    T.append(("edge_command_case", lines_of(["login sv01", "LOGIN sv01", "borrow B01", "BORROW B01", "mybooks", "MYBOOKS", "search lap", "Search lap", "quit", "Quit"])))
    T.append(("edge_unknown_commands", lines_of(["HELLO", "HELP", "BORROWW B01", "LOGINN sv01", "RETURNB01", "LIST", "LOGOUT", "x", "1", "?"])))
    T.append(("edge_empty_input", ""))
    T.append(("edge_only_blank_lines", "\n\n\r\n\r\n\n"))
    T.append(("edge_blank_line_is_400", lines_of(["LOGIN sv01", "", "MYBOOKS", "", "QUIT"])))
    T.append(("edge_no_final_newline", "LOGIN sv01\nMYBOOKS"))
    T.append(("edge_no_final_newline_quit", "LOGIN sv01\nQUIT"))
    T.append(("edge_all_readers_login", "".join(f"LOGIN sv{i:02d}\n" for i in range(0, 35))))
    T.append(("edge_copies_run_out_b01_b05", lines_of(["LOGIN sv10", "BORROW B01", "BORROW B05", "LOGIN sv11", "BORROW B01", "BORROW B05", "SEARCH lap", "LOGIN sv12", "BORROW B01", "BORROW B05"])))
    T.append(("edge_b03_three_copies", lines_of(["LOGIN sv13", "BORROW B03", "LOGIN sv14", "BORROW B03", "LOGIN sv15", "BORROW B03", "LOGIN sv16", "BORROW B03", "SEARCH he_dieu", "RETURN B03", "LOGIN sv14", "RETURN B03", "SEARCH He"])))
    T.append(("edge_search_matches_substring_anywhere", lines_of(["SEARCH ang", "SEARCH ng", "SEARCH g", "SEARCH ap_t", "SEARCH _C", "SEARCH _c", "SEARCH B01", "SEARCH |", "SEARCH Lap_trinh_mangg"])))
    T.append(("edge_search_does_not_need_login", lines_of(["SEARCH cau", "LOGIN sv01", "SEARCH cau"])))
    T.append(("edge_return_all_then_borrow_again", lines_of(["LOGIN sv17", "BORROW B01", "BORROW B02", "BORROW B03", "RETURN B01", "RETURN B02", "RETURN B03", "MYBOOKS", "BORROW B03", "BORROW B02", "BORROW B01", "MYBOOKS"])))
    # stream
    T.append(("stream_crlf", "LOGIN sv01\r\nBORROW B01\r\nMYBOOKS\r\nSEARCH lap\r\nQUIT\r\n"))
    T.append(("stream_crlf_errors", "LOGIN sv01\r\nBORROW B01\r\r\nBORROW B99\r\n\r\nQUIT\r\r\n"))
    T.append(("stream_cr_only_line", "\r\n\r\r\n\rLOGIN sv01\nMYBOOKS\n"))
    # robust
    T.append(("robust_many_tokens", lines_of(["LOGIN sv01", "MYBOOKS " + " ".join(["x"] * 40), "SEARCH " + " ".join(["lap"] * 40), " ".join(["x"] * 1000), "QUIT " + " ".join(["x"] * 40), "MYBOOKS"])))
    T.append(("robust_long_lines", "LOGIN sv01\nBORROW " + "B" * 3900 + "\nSEARCH " + "l" * 3900 + "\n" + "x" * 3990 + "\nMYBOOKS\n"))
    T.append(("robust_binary_bytes", lines_of(["LOGIN sv01", "BORROW B0\xe9", "SEARCH \xff", "\x01MYBOOKS", "MYBOOKS\x7f", "\xc3\xa9", "MYBOOKS"])))
    for k in range(6):
        lines = [O.random_line(rng) + rng.choice(["", "", "", "\r"]) for _ in range(400)]
        T.append((f"stress_random_{k}", "\n".join(lines) + "\n"))
    lines = ["LOGIN sv01"]
    for _ in range(3000):
        lines.append(rng.choice(["MYBOOKS", "BORROW B01", "BORROW B02", "BORROW B03", "RETURN B01", "RETURN B02", "RETURN B03", "SEARCH lap",
                                 "LOGIN sv%02d" % rng.randint(1, 6)]))
    T.append(("stress_long_session", "\n".join(lines) + "\n"))
    return [(n, d.encode("latin-1")) for n, d in T]
