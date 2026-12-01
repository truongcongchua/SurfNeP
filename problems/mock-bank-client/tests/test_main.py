# Thiết kế: docs/TEST-DESIGN.md. Phần chung: judge/runner/suite_exam_client.py (bộ chấm đóng vai server ngân hàng).
import suite_bank as B
from suite_exam_client import exam_client_suite

globals().update(exam_client_suite(
    framing="count",
    session=[("LOGIN 1001 1111", ["200 OK"]), ("BALANCE", ["200 OK 5000000"]),
             ("TRANSFER 1002 1500000", ["200 OK 3500000"]), ("TRANSFER 1003 9000000", ["409 INSUFFICIENT_FUNDS"]),
             ("HISTORY", ["200 OK 1", "OUT|1002|1500000"]), ("QUIT", ["200 OK"])],
    block_cmds=["HISTORY"],
    block_data=["IN|1003|20000", "OUT|1002|1500000", "OUT|1004|1"],
    block_err="401 NOT_LOGGED_IN",
    singles=[("LOGIN 1001 1111", "200 OK"), ("BALANCE", "200 OK 5000000"), ("TRANSFER 1002 1", "200 OK 4999999"),
             ("TRANSFER 1002 99999999", "409 INSUFFICIENT_FUNDS"), ("LOGIN 1001 0", "403 INVALID_ACCOUNT")],
    not_block=["HISTORY x", "history", "HISTORYX", "BALANCE"],
    not_block_reply="200 OK 2",
    Model=B.Model,
    pool=["LOGIN 1001 1111", "LOGIN 1002 2222", "BALANCE", "HISTORY", "HISTORY", "TRANSFER 1002 1000", "TRANSFER 1003 5",
          "TRANSFER 1001 7", "HELLO", "HISTORY x"],
    lookalikes=["END", "200 OK 5", "OUT|1002|1", "200 OK", "IN|1001|9", "409 INSUFFICIENT_FUNDS", "HISTORY", "0"],
))
