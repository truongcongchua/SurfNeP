# Thiết kế: docs/TEST-DESIGN.md. Phần chung: judge/runner/suite_exam_client.py (bộ chấm đóng vai server thư viện).
import suite_library as L
from suite_exam_client import exam_client_suite

globals().update(exam_client_suite(
    framing="end",
    session=[("SEARCH lap", ["200 OK", "B01|Lap_trinh_mang|2", "B05|Lap_trinh_C|2", "END"]), ("LOGIN sv01", ["200 OK"]),
             ("BORROW B02", ["200 OK"]), ("BORROW B02", ["409 ALREADY_BORROWED"]), ("BORROW B05", ["200 OK"]),
             ("MYBOOKS", ["200 OK", "B02|Mang_may_tinh", "B05|Lap_trinh_C", "END"]),
             ("RETURN B03", ["409 NOT_BORROWED"]), ("QUIT", ["200 OK"])],
    block_cmds=["MYBOOKS", "SEARCH lap", "SEARCH x", "SEARCH MYBOOKS"],
    block_data=["B01|Lap_trinh_mang", "B03|He_dieu_hanh", "B05|Lap_trinh_C"],
    block_err="401 NOT_LOGGED_IN",
    singles=[("LOGIN sv01", "200 OK"), ("BORROW B01", "200 OK"), ("RETURN B01", "200 OK"),
             ("BORROW B09", "404 BOOK_NOT_FOUND"), ("LOGIN sv99", "403 INVALID_ACCOUNT")],
    not_block=["MYBOOKS x", "mybooks", "search lap", "SEARCHX lap", "SEARCH", "MYBOOKSS", "x SEARCH lap"],
    Model=L.Model,
    pool=["LOGIN sv01", "LOGIN sv02", "SEARCH lap", "SEARCH xyz", "SEARCH _", "MYBOOKS", "MYBOOKS", "BORROW B01",
          "BORROW B02", "RETURN B01", "HELLO", "MYBOOKS x"],
    lookalikes=["ENDING|x|1", "END|x|2", " END", "end", "END ", "XEND", "200 OK", "404 NOT_FOUND", "B01|END|1"],
))
