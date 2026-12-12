"""Sinh test cho seat-hold-engine. Chạy: python judge/judge.py gentests problems/seat-hold-engine
Oracle (expected) viết độc lập với solution.c, dựa trên judge/runner/suite_hold.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "judge", "runner"))
import suite_hold as H  # noqa: E402


def expected(data):
    text = data.decode("latin-1")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return "".join(x + "\n" for x in H.engine_lines(lines))


def L(items):
    return "".join(x + "\n" for x in items)


def generate(rng):
    T = []
    T.append(("basic_hold_and_seats", L(["10", "0 user01 SEATS VN101", "0 user01 HOLD VN101 1A", "0 user01 SEATS VN101", "1 user02 HOLD VN101 1B,1C",
                                         "1 user02 SEATS VN101", "1 user02 MYHOLDS", "1 user01 MYHOLDS"])))
    T.append(("basic_pay", L(["10", "0 user01 HOLD VN101 1A,1B", "5 user01 PAY H1", "5 user01 MYHOLDS", "5 user01 SEATS VN101",
                              "100 user01 SEATS VN101", "100 user01 MYHOLDS"])))
    T.append(("basic_release", L(["10", "0 user01 HOLD VN101 1A", "0 user01 RELEASE H1", "0 user01 SEATS VN101", "0 user01 MYHOLDS",
                                  "0 user01 PAY H1", "0 user01 RELEASE H1", "0 user02 HOLD VN101 1A"])))
    T.append(("basic_expiry_boundary", L(["10", "100 user01 HOLD VN101 1A", "109 user02 SEATS VN101", "109 user02 HOLD VN101 1A",
                                          "110 user02 SEATS VN101", "110 user02 HOLD VN101 1A", "110 user01 MYHOLDS", "110 user02 MYHOLDS"])))
    T.append(("basic_expiry_before_every_check", L(["5", "0 user01 HOLD VN101 1A", "5 user02 HOLD VN101 1A", "5 user01 PAY H1", "5 user01 RELEASE H1",
                                                    "5 user01 MYHOLDS", "5 user02 PAY H2"])))
    T.append(("basic_expiry_on_bad_line", L(["5", "0 user01 HOLD VN101 1A", "5 user99 SEATS VN101", "5 SEATS VN101", "5", "5 user02 SEATS VN101"])))
    T.append(("basic_paid_never_expires", L(["5", "0 user01 HOLD VN101 1A,1B", "3 user01 PAY H1", "1000000 user02 SEATS VN101", "1000000 user02 HOLD VN101 1A",
                                             "1000000 user01 MYHOLDS", "1000000 user01 PAY H1", "1000000 user01 RELEASE H1"])))
    T.append(("basic_all_or_nothing", L(["100", "0 user01 HOLD VN101 2A", "0 user02 HOLD VN101 1A,2A,3A", "0 user02 SEATS VN101", "0 user02 MYHOLDS",
                                         "0 user02 HOLD VN101 1A,3A", "0 user02 SEATS VN101"])))
    T.append(("basic_two_pending_limit", L(["100", "0 user01 HOLD VN101 1A", "0 user01 HOLD VN101 1B", "0 user01 HOLD VN101 1C", "0 user01 PAY H1",
                                            "0 user01 HOLD VN101 1C", "0 user01 HOLD VN101 2A", "0 user01 RELEASE H2", "0 user01 HOLD VN101 2A",
                                            "0 user01 MYHOLDS", "0 user02 HOLD VN101 3A", "0 user02 HOLD VN101 3B", "0 user02 HOLD VN101 3C"])))
    T.append(("basic_limit_expired_does_not_count", L(["10", "0 user01 HOLD VN101 1A", "0 user01 HOLD VN101 1B", "0 user01 HOLD VN101 1C", "10 user01 HOLD VN101 1C",
                                                       "10 user01 HOLD VN101 2A", "10 user01 HOLD VN101 2B", "10 user01 MYHOLDS"])))
    T.append(("basic_not_found_and_other_owner", L(["100", "0 user01 HOLD VN101 1A", "0 user02 PAY H1", "0 user02 RELEASE H1", "0 user02 PAY H2",
                                                    "0 user01 PAY H2", "0 user01 RELEASE H9", "0 user01 PAY H1", "0 user02 MYHOLDS"])))
    T.append(("basic_check_order_hold", L(["100", "0 user01 HOLD XX999 9Z", "0 user01 HOLD VN101 9Z", "0 user01 HOLD VJ202 3A", "0 user01 HOLD VN101 1A",
                                           "0 user01 HOLD VN101 1B", "0 user01 HOLD VN101 1C", "0 user01 HOLD VN101 1A,9Z", "0 user01 HOLD VN101 1A,1A",
                                           "0 user01 HOLD VN101 1A,2A", "0 user01 HOLD VN101 9Z,1A"])))
    T.append(("basic_check_order_pay", L(["5", "0 user01 HOLD VN101 1A", "0 user01 HOLD VN101 1B", "0 user01 PAY H2", "0 user01 RELEASE H1",
                                          "5 user01 PAY H2", "5 user01 RELEASE H2", "5 user01 PAY H1", "5 user01 PAY H3"])))
    T.append(("basic_flights_independent", L(["100", "0 user01 HOLD VN101 1A", "0 user02 HOLD VJ202 1A", "0 user02 SEATS VJ202", "0 user02 SEATS VN101",
                                              "0 user01 SEATS VJ202"])))
    T.append(("basic_seats_all_taken_none", L(["100", "0 user01 HOLD VJ202 1A,1B", "0 user02 HOLD VJ202 2A,2B", "0 user03 SEATS VJ202", "0 user03 HOLD VJ202 1A",
                                               "0 user01 RELEASE H1", "0 user03 SEATS VJ202"])))
    T.append(("basic_hold_ids_global", L(["100", "0 user01 HOLD VN101 1A", "0 user02 HOLD VN101 1B", "0 user01 HOLD VN101 1A", "0 user03 HOLD VN101 1C",
                                          "0 user01 RELEASE H1", "0 user01 HOLD VN101 1A", "0 user01 MYHOLDS", "0 user02 MYHOLDS"])))
    T.append(("basic_released_id_gone", L(["100", "0 user01 HOLD VN101 1A", "0 user01 RELEASE H1", "0 user01 RELEASE H1", "0 user01 PAY H1", "0 user01 MYHOLDS"])))

    # ----- biên -----
    T.append(("edge_T_1", L(["1", "5 user01 HOLD VN101 1A", "5 user02 HOLD VN101 1A", "6 user02 HOLD VN101 1A", "6 user01 PAY H1", "6 user02 PAY H2",
                             "6 user01 MYHOLDS", "6 user02 MYHOLDS"])))
    T.append(("edge_T_3600", L(["3600", "0 user01 HOLD VN101 1A", "3599 user02 HOLD VN101 1A", "3600 user02 HOLD VN101 1A", "3600 user01 MYHOLDS"])))
    T.append(("edge_time_large", L(["3600", "1000000000 user01 HOLD VN101 1A", "1000003599 user02 SEATS VN101", "1000003600 user02 SEATS VN101"])))
    T.append(("edge_same_second_many", L(["10"] + [f"7 user{i:02d} HOLD VN101 {s}" for i, s in enumerate(["1A", "1B", "1C", "2A", "2B", "2C", "3A", "3B", "3C"], 1)]
                                         + ["7 user10 HOLD VN101 1A", "7 user10 SEATS VN101", "17 user10 SEATS VN101"])))
    seats = ["1A", "9Z", "0A", "1a", "A1", "11", "1AB", "A", "1", "", "1A,", ",1A", "1A,,1B", "1A,1B,1C,2A", "1A,1B,1C,2A,2B", "1A,1A", "1A,1B,1A", "2A,1A",
             "1A ,1B", "3A", "3C", "4A", "1Z", "1A;1B", "1A.1B", "1,A", "@A", "1[", "1_", "1\xc1", "1@", ":A", "/A", "1`", "9@"]
    T.append(("edge_seat_syntax_vn101", L(["100"] + [f"0 user01 HOLD VN101 {s}" for s in seats] + ["0 user01 MYHOLDS"])))
    T.append(("edge_seat_syntax_vj202", L(["100"] + [f"0 user01 HOLD VJ202 {s}" for s in seats] + ["0 user01 MYHOLDS"])))
    ids = ["H1", "H2", "H0", "H00", "H01", "H10", "H99999", "H100000", "H123456", "h1", "H", "1", "HH1", "H1x", "xH1", "H-1", "H+1", "H1.0", "H 1", "H1,H2",
           "", "H\xb2"]
    T.append(("edge_hold_id_syntax", L(["100", "0 user01 HOLD VN101 1A", "0 user01 HOLD VN101 1B"] + [f"0 user01 PAY {i}" for i in ids] + [f"0 user01 RELEASE {i}" for i in ids])))
    flights = ["VN101", "VJ202", "vn101", "Vn101", "VN102", "VN10", "VN1011", "VJ201", "XX999", "VN101 ", "V", "", "101", "VN-101", "VJ202x"]
    T.append(("edge_flight_names", L(["100"] + [f"0 user01 SEATS {f}" for f in flights] + [f"0 user01 HOLD {f} 1A" for f in flights])))
    users = ["user01", "user32", "user00", "user33", "user1", "user001", "User01", "USER01", "bank", "admin", "user0a", "usera1", "user-1", "xuser01", "user01x", ""]
    T.append(("edge_users", L(["100"] + [f"0 {u} SEATS VN101" for u in users] + [f"0 {u} HOLD VN101 1A" for u in users][:6] + ["0 user01 MYHOLDS"])))
    T.append(("edge_token_counts", L(["100", "0 user01 SEATS", "0 user01 SEATS VN101 x", "0 user01 HOLD", "0 user01 HOLD VN101", "0 user01 HOLD VN101 1A x", "0 user01 PAY",
                                      "0 user01 PAY H1 x", "0 user01 RELEASE", "0 user01 RELEASE H1 x", "0 user01 MYHOLDS x", "0 user01", "0", "0 user01 HOLD VN101 1A",
                                      "0 user01 PAY H1"])))
    T.append(("edge_command_case", L(["100", "0 user01 seats VN101", "0 user01 Seats VN101", "0 user01 hold VN101 1A", "0 user01 Hold VN101 1A", "0 user01 pay H1",
                                      "0 user01 myholds", "0 user01 MyHolds", "0 user01 release H1", "0 user01 HOLD VN101 1A"])))
    T.append(("edge_unknown_commands", L(["100", "0 user01 LOGIN user01 123456", "0 user01 QUIT", "0 user01 CANCEL H1", "0 user01 BUY VN101 1A", "0 user01 SEATSX VN101",
                                          "0 user01 HOLDS", "0 user01 LIST", "0 user01 x", "0 user01 1", "0 user01 ?"])))
    T.append(("edge_only_first_line", "5\n"))
    T.append(("edge_empty_input", ""))
    T.append(("edge_blank_lines", L(["5", "", "0 user01 HOLD VN101 1A", "", "6 user01 MYHOLDS", " "])))
    T.append(("edge_no_final_newline", "10\n0 user01 HOLD VN101 1A\n1 user01 MYHOLDS"))
    T.append(("edge_no_final_newline_expiry", "10\n0 user01 HOLD VN101 1A\n10 user01 MYHOLDS"))
    T.append(("edge_hold_ids_up_to_many", L(["1"] + [f"{i} user{(i % 32) + 1:02d} HOLD VN101 1A" for i in range(0, 400)] + ["400 user01 MYHOLDS", "400 user02 MYHOLDS"])))

    # ----- dòng và byte -----
    T.append(("stream_crlf", "10\r\n0 user01 HOLD VN101 1A\r\n1 user01 MYHOLDS\r\n11 user01 MYHOLDS\r\n"))
    T.append(("stream_crlf_errors", "10\r\n0 user01 HOLD VN101 1A\r\r\n1 user01 PAY x\r\n\r\n11 user01 MYHOLDS\r\r\n"))
    T.append(("stream_cr_only_line", "10\r\n\r\n\r\r\n\r0 user01 SEATS VN101\n0 user01 SEATS VJ202\n"))
    T.append(("robust_extra_spaces_tabs", L(["10", "0 user01 HOLD VN101 1A", "0 user01 HOLD VN101 1B\t", "\t0 user01 MYHOLDS", "0 user01 MYHOLDS\t", "0\tuser01 MYHOLDS",
                                            "0 user01\tMYHOLDS", " ", "\t", "0 user01 MYHOLDS "])))
    T.append(("robust_many_tokens", L(["10", "0 user01 HOLD VN101 1A", "0 user01 SEATS " + " ".join(["VN101"] * 40), " ".join(["x"] * 1000), "0 user01 MYHOLDS " + " ".join(["x"] * 40),
                                       "0 user01 MYHOLDS"])))
    T.append(("robust_long_lines", "10\n0 user01 HOLD VN101 1A\n0 user01 HOLD VN101 " + "1A," * 1300 + "\n0 user01 SEATS " + "V" * 3900 + "\n" + "x" * 3990 + "\n0 user01 MYHOLDS\n"))
    T.append(("robust_binary_bytes", L(["10", "0 user01 HOLD VN101 1A", "0 user01 HOLD VN101 1\xc1", "0 user01 HOLD VN\xe9 1A", "\x010 user01 MYHOLDS", "0 user01 MYHOLDS\x7f",
                                        "\xc3\xa9", "0 \x1b[31muser01 MYHOLDS", "0 user01 MYHOLDS\x0b", "0 user01 MYHOLDS"])))

    # ----- ngẫu nhiên so với mô hình -----
    for k, (T_, cnt) in enumerate([(1, 300), (2, 300), (5, 300), (10, 400), (60, 400), (3600, 400), (4, 600), (7, 600)]):
        lines = H.engine_random_lines(rng, cnt, T_)
        lines = [lines[0]] + [x + rng.choice(["", "", "", "\r"]) for x in lines[1:]]
        T.append((f"stress_random_{k}", "\n".join(lines) + "\n"))
    # ít người, ít ghế, T nhỏ: các lượt giữ hết hạn và lại được giữ liên tục
    t = 0
    lines = ["3"]
    for _ in range(3000):
        t += rng.choice([0, 0, 1, 1, 2, 3, 4])
        who = rng.choice(["user01", "user02", "user03"])
        lines.append(f"{t} {who} " + rng.choice(["HOLD VJ202 1A", "HOLD VJ202 1B", "HOLD VJ202 2A,2B", "HOLD VJ202 1A,1B", "SEATS VJ202", "MYHOLDS",
                                                  f"PAY H{rng.randint(1, 60)}", f"RELEASE H{rng.randint(1, 60)}", f"PAY H{rng.randint(1, 8)}"]))
    T.append(("stress_long_session_few_seats", "\n".join(lines) + "\n"))
    big = H.engine_random_lines(rng, 20000, 30, step_max=20)
    T.append(("stress_big_input", "\n".join(big) + "\n"))
    return [(n, b"".join(c.encode("latin-1") if ord(c) < 256 else c.encode("utf-8") for c in d)) for n, d in T]
