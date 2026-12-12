"""Sinh test cho order-state-engine. Chạy: python judge/judge.py gentests problems/order-state-engine
Oracle (expected) viết độc lập với solution.c, dựa trên judge/runner/suite_pay.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "judge", "runner"))
import suite_pay as P  # noqa: E402


def expected(data):
    text = data.decode("latin-1")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    out = P.engine_lines(lines)
    return "".join(x + "\n" for x in out)


def L(items):
    return "".join(x + "\n" for x in items)


def generate(rng):
    T = []
    T.append(("basic_create_and_status", L(["user01 ORDER 150000", "user01 STATUS ORD0001", "user02 ORDER 1", "user02 STATUS ORD0002",
                                            "bank STATUS ORD0001", "bank STATUS ORD0002"])))
    T.append(("basic_confirm_success", L(["user01 ORDER 150000", "bank CONFIRM ORD0001 150000 SUCCESS", "user01 STATUS ORD0001",
                                          "user01 LIST"])))
    T.append(("basic_confirm_fail", L(["user01 ORDER 150000", "bank CONFIRM ORD0001 150000 FAIL", "user01 STATUS ORD0001",
                                       "user01 LIST"])))
    T.append(("basic_cancel", L(["user01 ORDER 5", "user01 CANCEL ORD0001", "user01 STATUS ORD0001", "user01 LIST"])))
    T.append(("basic_list_own_orders_only", L(["user01 ORDER 10", "user02 ORDER 20", "user01 ORDER 30", "user03 LIST", "user01 LIST",
                                               "user02 LIST", "bank CONFIRM ORD0002 20 SUCCESS", "user02 LIST", "user01 LIST"])))
    T.append(("basic_repeated_confirm_is_harmless", L(["user01 ORDER 777", "bank CONFIRM ORD0001 777 SUCCESS",
                                                       "bank CONFIRM ORD0001 777 SUCCESS", "bank CONFIRM ORD0001 777 SUCCESS",
                                                       "user01 LIST", "bank CONFIRM ORD0001 777 FAIL", "user01 STATUS ORD0001",
                                                       "user01 ORDER 5", "user01 LIST"])))
    T.append(("basic_repeated_fail", L(["user01 ORDER 777", "bank CONFIRM ORD0001 777 FAIL", "bank CONFIRM ORD0001 777 FAIL",
                                        "bank CONFIRM ORD0001 777 SUCCESS", "user01 CANCEL ORD0001"])))
    T.append(("basic_amount_mismatch", L(["user01 ORDER 1000", "bank CONFIRM ORD0001 999 SUCCESS", "bank CONFIRM ORD0001 1001 FAIL",
                                          "user01 STATUS ORD0001", "bank CONFIRM ORD0001 1000 SUCCESS",
                                          "bank CONFIRM ORD0001 999 SUCCESS", "bank CONFIRM ORD0001 999 FAIL"])))
    T.append(("basic_cancelled_never_confirmed", L(["user01 ORDER 1000", "user01 CANCEL ORD0001", "bank CONFIRM ORD0001 1000 SUCCESS",
                                                    "bank CONFIRM ORD0001 1000 FAIL", "user01 CANCEL ORD0001", "user01 STATUS ORD0001"])))
    T.append(("basic_cancel_after_final", L(["user01 ORDER 1", "user01 ORDER 2", "bank CONFIRM ORD0001 1 SUCCESS",
                                             "bank CONFIRM ORD0002 2 FAIL", "user01 CANCEL ORD0001", "user01 CANCEL ORD0002",
                                             "user01 LIST"])))
    T.append(("basic_not_your_order", L(["user01 ORDER 1", "user02 STATUS ORD0001", "user02 CANCEL ORD0001", "user01 STATUS ORD0001",
                                         "user01 LIST", "bank STATUS ORD0001"])))
    T.append(("basic_forbidden", L(["user01 ORDER 1", "user01 CONFIRM ORD0001 1 SUCCESS", "bank ORDER 5", "bank LIST", "bank CANCEL ORD0001",
                                    "user01 STATUS ORD0001"])))
    T.append(("basic_check_order", L(["user01 ORDER 1", "bank CONFIRM ORD0009 1 SUCCESS", "user02 CONFIRM ORD0009 1 SUCCESS",
                                      "user02 CONFIRM ORD0001 9 NOPE", "user02 STATUS ORD0009", "user02 STATUS ORD0001",
                                      "user02 CANCEL ORD0009", "user02 CANCEL ORD0001", "bank CONFIRM ORD0001 9 SUCCESS",
                                      "bank CANCEL ORD0001", "bank CANCEL ORD0009", "bank CANCEL x"])))
    T.append(("basic_codes_sequential_across_users", L(["user01 ORDER 1", "user02 ORDER 1", "user01 ORDER 1", "user32 ORDER 1",
                                                        "user02 ORDER 1"])))
    T.append(("basic_failed_commands_change_nothing", L(["user01 ORDER 100", "user01 ORDER 0", "user01 ORDER x", "user02 CANCEL ORD0001",
                                                         "user02 CONFIRM ORD0001 100 SUCCESS", "bank CONFIRM ORD0001 101 SUCCESS",
                                                         "bank CONFIRM ORD0001 100 MAYBE", "user01 STATUS ORD0001", "user01 LIST"])))

    # ----- biên -----
    accts = ["user01", "user09", "user10", "user19", "user20", "user32", "bank", "user00", "user33", "user1", "user001", "User01",
             "USER01", "Bank", "BANK", "banks", "ban", "user0a", "usera1", "user-1", "user 1", "xuser01", "user01x", "admin", "",
             "user99", "bank1", "usér01"]
    T.append(("edge_accounts", "".join(f"{a} LIST\n" for a in accts)))
    amounts = ["1", "2", "999999999", "1000000000", "0", "00", "000000000", "000000001", "0000000001", "000000000001", "01", "0100",
               "-1", "+1", "1x", "x1", "1.5", "1e3", "0x10", "1,000", "٣", "5\xb2", "123456789", "100000000"]
    T.append(("edge_amounts_create", "".join(f"user01 ORDER {a}\n" for a in amounts) + "user01 LIST\nuser01 STATUS ORD0001\n"))
    T.append(("edge_amounts_confirm", "user01 ORDER 1000\n" + "".join(f"bank CONFIRM ORD0001 {a} SUCCESS\n" for a in
                                                                      ["1000", "01000", "0001000", "0", "1000x", "1e3", "-1000", "1000.0",
                                                                       "+1000", "1001", "999", "10000", "100"])))
    codes = ["ORD0001", "ORD0002", "ORD0000", "ORD9999", "ORD0010", "ORD1", "ORD01", "ORD001", "ORD00001", "ORD000001", "ord0001",
             "Ord0001", "ORD000a", "ORD-001", "ORD+001", "ORD 001", "XRD0001", "0001", "ORDER0001", "ORD0001x", "xORD0001", "", "ORD", "O"]
    T.append(("edge_codes_status", "user01 ORDER 5\nuser01 ORDER 6\n" + "".join(f"user01 STATUS {c}\n" for c in codes)))
    T.append(("edge_codes_cancel_confirm", "user01 ORDER 5\n" + "".join(f"user01 CANCEL {c}\nbank CONFIRM {c} 5 SUCCESS\n" for c in codes)))
    T.append(("edge_confirm_results", "user01 ORDER 5\n" + "".join(f"bank CONFIRM ORD0001 5 {r}\n" for r in
                                                                  ["SUCCESS", "success", "Success", "FAIL", "FAILED", "FAILURE", "OK",
                                                                   "PAID", "SUCCES", "SUCCESS1", "", "0", "FAIL "])))
    T.append(("edge_token_counts", L(["user01 ORDER 5", "user01", "user01 ORDER", "user01 ORDER 5 5", "user01 ORDER 5 5 5", "user01 LIST x",
                                      "user01 LIST x y", "user01 STATUS", "user01 STATUS ORD0001 x", "user01 CANCEL", "user01 CANCEL ORD0001 x",
                                      "bank CONFIRM", "bank CONFIRM ORD0001", "bank CONFIRM ORD0001 5", "bank CONFIRM ORD0001 5 SUCCESS x",
                                      "bank CONFIRM ORD0001 5 SUCCESS SUCCESS", "bank", "bank LIST", "bank STATUS"])))
    T.append(("edge_command_case", L(["user01 order 5", "user01 Order 5", "user01 ORDER 5", "user01 list", "user01 List", "user01 status ORD0001",
                                      "user01 cancel ORD0001", "bank confirm ORD0001 5 SUCCESS", "bank Confirm ORD0001 5 SUCCESS"])))
    T.append(("edge_unknown_commands", L(["user01 HELLO", "user01 LOGIN user01 123456", "user01 QUIT", "bank QUIT", "user01 LISTX", "user01 ORDERR 5",
                                          "user01 PAY ORD0001", "user01 REFUND ORD0001", "user01 x", "user01 1", "user01 ?", "bank CONFIRMED ORD0001 5 FAIL"])))
    T.append(("edge_empty_input", ""))
    T.append(("edge_only_blank_lines", "\n\n\r\n\r\n\n"))
    T.append(("edge_blank_lines_between", L(["user01 ORDER 5", "", "user01 LIST", "", "", "user01 STATUS ORD0001"])))
    T.append(("edge_no_final_newline", "user01 ORDER 5\nuser01 LIST"))
    T.append(("edge_no_final_newline_confirm", "user01 ORDER 5\nbank CONFIRM ORD0001 5 SUCCESS"))
    T.append(("edge_first_command_is_status", L(["user01 STATUS ORD0001", "user01 CANCEL ORD0001", "bank CONFIRM ORD0001 5 SUCCESS", "user01 LIST"])))
    # nhiều đơn: nhiều chủ, đủ trạng thái, LIST dài
    lines = []
    for i in range(1, 41):
        lines.append(f"user{(i % 3) + 1:02d} ORDER {i * 10}")
    for i in range(1, 41):
        if i % 4 == 0:
            lines.append(f"bank CONFIRM ORD{i:04d} {i * 10} SUCCESS")
        elif i % 4 == 1:
            lines.append(f"bank CONFIRM ORD{i:04d} {i * 10} FAIL")
        elif i % 4 == 2:
            lines.append(f"user{(i % 3) + 1:02d} CANCEL ORD{i:04d}")
    lines += ["user01 LIST", "user02 LIST", "user03 LIST", "user04 LIST"]
    T.append(("edge_many_orders_three_owners", L(lines)))
    T.append(("edge_max_code_9999", L([f"user01 ORDER {i}" for i in range(1, 10000)] + ["user01 STATUS ORD9999", "user01 STATUS ORD0000",
                                                                                          "bank CONFIRM ORD9999 9999 SUCCESS", "user01 STATUS ORD9999"])))

    # ----- dòng và byte -----
    T.append(("stream_crlf", "user01 ORDER 5\r\nuser01 LIST\r\nbank CONFIRM ORD0001 5 SUCCESS\r\nuser01 STATUS ORD0001\r\n"))
    T.append(("stream_crlf_errors", "user01 ORDER 5\r\r\nuser01 ORDER x\r\n\r\nbank CONFIRM ORD0001 5 FAIL\r\r\n"))
    T.append(("stream_cr_only_line", "\r\n\r\r\n\ruser01 ORDER 5\nuser01 LIST\n"))
    T.append(("robust_extra_spaces_tabs", L(["user01 ORDER 5", "user01 ORDER 5\t", "\tuser01 LIST", "user01 LIST\t", "user01\tLIST",
                                             "user01 ORDER\t5", " ", "\t", "user01 LIST "])))
    T.append(("robust_many_tokens", L(["user01 ORDER 5", "user01 LIST " + " ".join(["x"] * 40), "user01 ORDER " + " ".join(["5"] * 40),
                                       " ".join(["x"] * 1000), "bank CONFIRM " + " ".join(["ORD0001"] * 40), "user01 LIST"])))
    T.append(("robust_long_lines", "user01 ORDER 5\nuser01 ORDER " + "9" * 3900 + "\nuser01 STATUS " + "ORD0001" * 500 + "\n" + "x" * 3990 +
                                   "\nuser01 LIST\n"))
    T.append(("robust_binary_bytes", L(["user01 ORDER 5", "user01 ORDER 5\xe9", "user01 ORDER \xff", "\x01user01 LIST", "user01 LIST\x7f",
                                        "\xc3\xa9", "\x1b[31muser01 LIST", "bank CONFIRM ORD0001 5 SUCCESS\x0b", "user01 LIST"])))

    # ----- khối lượng: so với mô hình -----
    for k in range(6):
        lines = [P.engine_random_line(rng) + rng.choice(["", "", "", "\r"]) for _ in range(400)]
        T.append((f"stress_random_{k}", "\n".join(lines) + "\n"))
    # phiên dài với ít đơn để trạng thái cuối bị chạm đi chạm lại
    lines = []
    for _ in range(3000):
        who = rng.choice(["user01", "user02", "bank", "bank"])
        if who == "bank":
            lines.append(f"bank CONFIRM ORD{rng.randint(1, 8):04d} {rng.choice([100, 200, 300])} {rng.choice(['SUCCESS', 'FAIL'])}")
        else:
            lines.append(f"{who} " + rng.choice(["ORDER 100", "ORDER 200", "ORDER 300", "LIST", f"STATUS ORD{rng.randint(1, 8):04d}",
                                                  f"CANCEL ORD{rng.randint(1, 8):04d}"]))
    T.append(("stress_long_session_few_orders", "\n".join(lines) + "\n"))
    big = [P.engine_random_line(rng) for _ in range(10000)]
    T.append(("stress_big_input", "\n".join(big) + "\n"))
    return [(n, b"".join(c.encode("latin-1") if ord(c) < 256 else c.encode("utf-8") for c in d)) for n, d in T]
