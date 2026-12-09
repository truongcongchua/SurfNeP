# Thiết kế: docs/TEST-DESIGN.md. Bộ chấm đóng vai server tài khoản; client đọc kịch bản lệnh từ tệp, in "lệnh -> phản hồi".
import os
import socket
import time

from njlib import WA, Fail, cases, group, sample, timeout

GREET = "100 OK WELCOME"


def script_file(ctx, text, name="script.txt"):
    path = os.path.join(ctx.workdir, name)
    with open(path, "wb") as fh:
        fh.write(text if isinstance(text, bytes) else text.encode())
    os.chmod(path, 0o644)
    return name


def start(ctx, text, greet=GREET, slow_greet=False):
    f = script_file(ctx, text)
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port, f)
    conn = srv.accept()
    if greet is not None:
        if slow_greet:
            conn.send_slowly(greet + "\n", chunk=1, delay=0.003)
        else:
            conn.send(greet + "\n")
    return cli, conn


def step(conn, cmd, reply, slow=False):
    """Server nhận ĐÚNG cmd + '\\n' rồi trả một dòng phản hồi."""
    conn.expect_bytes((cmd + "\n").encode(), timeout=1.5)
    if slow:
        conn.send_slowly(reply + "\n", chunk=1, delay=0.003)
    else:
        conn.send(reply + "\n")


def finish(cli, lines, code=0):
    c = cli.wait(timeout=3.0)
    if c != code:
        raise Fail(WA, f"client phải thoát mã {code}, nhận được {c}")
    want = "".join(x + "\n" for x in lines)
    got = cli.stdout()
    if got != want:
        raise Fail(WA, f"stdout mong đợi {want!r:.400}, nhận được {got!r:.400}")


@sample
def test_session(ctx):
    """Kịch bản đăng nhập: LOGIN, WHOAMI, QUIT; client in lời chào rồi 'lệnh -> phản hồi' cho từng lệnh"""
    cli, conn = start(ctx, "LOGIN an 1234\nWHOAMI\nQUIT\n")
    step(conn, "LOGIN an 1234", "100 OK an")
    step(conn, "WHOAMI", "100 OK an")
    step(conn, "QUIT", "100 OK")
    finish(cli, ["* " + GREET, "LOGIN an 1234 -> 100 OK an", "WHOAMI -> 100 OK an", "QUIT -> 100 OK"])


@sample
def test_server_full(ctx):
    """Lời chào '500 FULL': in '* 500 FULL', không gửi gì, thoát mã 0"""
    cli, conn = start(ctx, "LOGIN an 1234\nQUIT\n", greet="500 FULL")
    conn.expect_silence(0.3)
    finish(cli, ["* 500 FULL"])


# ---------------- basic ----------------

@group("basic")
def test_crlf_script(ctx):
    """Tệp kịch bản kiểu Windows ('\\r\\n'): lệnh gửi đi và in ra không có '\\r'"""
    cli, conn = start(ctx, "LOGIN an 1234\r\nWHOAMI\r\nQUIT\r\n")
    step(conn, "LOGIN an 1234", "100 OK an")
    step(conn, "WHOAMI", "100 OK an")
    step(conn, "QUIT", "100 OK")
    finish(cli, ["* " + GREET, "LOGIN an 1234 -> 100 OK an", "WHOAMI -> 100 OK an", "QUIT -> 100 OK"])


@group("basic")
def test_comments_and_blank_lines_skipped(ctx):
    """Dòng trống và dòng bắt đầu bằng '#' bị bỏ qua: không gửi cho server"""
    cli, conn = start(ctx, "# dang nhap\n\nLOGIN an 1234\n\n# het\nQUIT\n")
    step(conn, "LOGIN an 1234", "100 OK an")
    step(conn, "QUIT", "100 OK")
    finish(cli, ["* " + GREET, "LOGIN an 1234 -> 100 OK an", "QUIT -> 100 OK"])


@group("basic")
def test_last_line_without_newline(ctx):
    """Dòng cuối của tệp không có '\\n': vẫn được gửi (kèm một '\\n') và in"""
    cli, conn = start(ctx, "WHOAMI\nQUIT")
    step(conn, "WHOAMI", "204 LOGIN FIRST")
    step(conn, "QUIT", "100 OK")
    finish(cli, ["* " + GREET, "WHOAMI -> 204 LOGIN FIRST", "QUIT -> 100 OK"])


@group("basic")
def test_stops_at_quit(ctx):
    """Sau QUIT không gửi thêm lệnh nào dù kịch bản còn dòng"""
    cli, conn = start(ctx, "QUIT\nWHOAMI\nLOGIN a b\n")
    step(conn, "QUIT", "100 OK")
    conn.expect_closed(timeout=1.5)
    finish(cli, ["* " + GREET, "QUIT -> 100 OK"])


@group("basic")
def test_script_without_quit(ctx):
    """Kịch bản hết mà không có QUIT: đóng kết nối, thoát mã 0"""
    cli, conn = start(ctx, "WHOAMI\nLOGOUT\n")
    step(conn, "WHOAMI", "204 LOGIN FIRST")
    step(conn, "LOGOUT", "204 LOGIN FIRST")
    conn.expect_closed(timeout=1.5)
    finish(cli, ["* " + GREET, "WHOAMI -> 204 LOGIN FIRST", "LOGOUT -> 204 LOGIN FIRST"])


@group("basic")
def test_empty_script(ctx):
    """Kịch bản rỗng: chỉ in lời chào, đóng kết nối, thoát mã 0"""
    cli, conn = start(ctx, "")
    conn.expect_closed(timeout=1.5)
    finish(cli, ["* " + GREET])


# ---------------- edge ----------------

@group("edge")
def test_quit_must_match_exactly(ctx):
    """'QUIT now', 'quit', 'QUIT ' không phải QUIT: tiếp tục gửi các lệnh sau"""
    cli, conn = start(ctx, "QUIT now\nquit\nWHOAMI\nQUIT\n")
    step(conn, "QUIT now", "201 INVALID")
    step(conn, "quit", "999 UNKNOWN ERROR")
    step(conn, "WHOAMI", "204 LOGIN FIRST")
    step(conn, "QUIT", "100 OK")
    finish(cli, ["* " + GREET, "QUIT now -> 201 INVALID", "quit -> 999 UNKNOWN ERROR", "WHOAMI -> 204 LOGIN FIRST", "QUIT -> 100 OK"])


@group("edge")
def test_spaces_preserved(ctx):
    """Dấu cách đầu/cuối/giữa dòng lệnh được gửi nguyên văn (chỉ bỏ '\\r' và '\\n')"""
    cli, conn = start(ctx, "LOGIN  an   1234 \n  WHOAMI\nQUIT\n")
    step(conn, "LOGIN  an   1234 ", "201 INVALID")
    step(conn, "  WHOAMI", "999 UNKNOWN ERROR")
    step(conn, "QUIT", "100 OK")
    finish(cli, ["* " + GREET, "LOGIN  an   1234  -> 201 INVALID", "  WHOAMI -> 999 UNKNOWN ERROR", "QUIT -> 100 OK"])


@group("edge")
@cases((200,), (1000,), title="Lệnh dài {0} byte")
def test_long_command(ctx, n):
    cmd = "REGISTER " + "a" * (n - 9)
    cli, conn = start(ctx, cmd + "\nQUIT\n")
    step(conn, cmd, "201 INVALID")
    step(conn, "QUIT", "100 OK")
    finish(cli, ["* " + GREET, f"{cmd} -> 201 INVALID", "QUIT -> 100 OK"])


@group("edge")
def test_reply_with_percent(ctx):
    """Phản hồi có '%' và '\\\\' in nguyên văn"""
    cli, conn = start(ctx, "WHOAMI\nQUIT\n")
    step(conn, "WHOAMI", "100 OK 100% %s %d \\n")
    step(conn, "QUIT", "100 OK")
    finish(cli, ["* " + GREET, "WHOAMI -> 100 OK 100% %s %d \\n", "QUIT -> 100 OK"])


@group("edge")
def test_hash_inside_line_is_not_comment(ctx):
    """'#' chỉ là chú thích khi nằm ĐẦU dòng; 'REGISTER a#b pass' vẫn được gửi"""
    cli, conn = start(ctx, "REGISTER a#b pass\nQUIT\n")
    step(conn, "REGISTER a#b pass", "201 INVALID")
    step(conn, "QUIT", "100 OK")
    finish(cli, ["* " + GREET, "REGISTER a#b pass -> 201 INVALID", "QUIT -> 100 OK"])


# ---------------- stream ----------------

@group("stream")
def test_greeting_byte_by_byte(ctx):
    """Lời chào đến từng byte một"""
    cli, conn = start(ctx, "WHOAMI\nQUIT\n", slow_greet=True)
    step(conn, "WHOAMI", "204 LOGIN FIRST")
    step(conn, "QUIT", "100 OK")
    finish(cli, ["* " + GREET, "WHOAMI -> 204 LOGIN FIRST", "QUIT -> 100 OK"])


@group("stream")
def test_replies_byte_by_byte(ctx):
    """Mỗi phản hồi đến từng byte một: client chưa gửi lệnh kế khi chưa đủ dòng"""
    cli, conn = start(ctx, "LOGIN an 1234\nWHOAMI\nQUIT\n")
    step(conn, "LOGIN an 1234", "100 OK an", slow=True)
    step(conn, "WHOAMI", "100 OK an", slow=True)
    step(conn, "QUIT", "100 OK", slow=True)
    finish(cli, ["* " + GREET, "LOGIN an 1234 -> 100 OK an", "WHOAMI -> 100 OK an", "QUIT -> 100 OK"])


@group("stream")
def test_reply_split_in_two(ctx):
    """Phản hồi bị cắt đôi, nửa sau đến muộn 0.2 giây"""
    cli, conn = start(ctx, "WHOAMI\nQUIT\n")
    conn.expect_bytes(b"WHOAMI\n", timeout=1.5)
    conn.send("100 OK ")
    time.sleep(0.2)
    conn.send("an\n")
    step(conn, "QUIT", "100 OK")
    finish(cli, ["* " + GREET, "WHOAMI -> 100 OK an", "QUIT -> 100 OK"])


@group("stream")
def test_waits_for_reply_before_next_command(ctx):
    """Server trả lời chậm 0.3 giây: client không được gửi dồn lệnh kế"""
    cli, conn = start(ctx, "WHOAMI\nLOGOUT\nQUIT\n")
    conn.expect_bytes(b"WHOAMI\n", timeout=1.5)
    conn.expect_silence(0.3)
    conn.send("204 LOGIN FIRST\n")
    step(conn, "LOGOUT", "204 LOGIN FIRST")
    step(conn, "QUIT", "100 OK")
    finish(cli, ["* " + GREET, "WHOAMI -> 204 LOGIN FIRST", "LOGOUT -> 204 LOGIN FIRST", "QUIT -> 100 OK"])


# ---------------- robust ----------------

@group("robust")
def test_script_missing(ctx):
    """Tệp kịch bản không tồn tại: báo lỗi, thoát mã khác 0, KHÔNG kết nối tới server"""
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port, "khong-co.txt")
    if cli.wait(timeout=3) == 0:
        raise Fail(WA, "không mở được kịch bản: client phải thoát mã khác 0")
    try:
        srv.accept(timeout=0.3)
    except Exception:
        return
    raise Fail(WA, "không mở được kịch bản thì không được kết nối tới server")


@group("robust")
def test_connection_refused(ctx):
    """Server không mở cổng: báo lỗi, thoát mã khác 0"""
    f = script_file(ctx, "QUIT\n")
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    cli = ctx.run_client("127.0.0.1", port, f)
    if cli.wait(timeout=3) == 0:
        raise Fail(WA, "không kết nối được: client phải thoát mã khác 0")


@group("robust")
def test_server_closes_after_greeting(ctx):
    """Server đóng kết nối ngay sau lời chào: in lời chào, thoát mã 0, không treo"""
    cli, conn = start(ctx, "WHOAMI\nQUIT\n")
    time.sleep(0.1)
    conn.close()
    finish(cli, ["* " + GREET])


@group("robust")
def test_server_closes_mid_script(ctx):
    """Server nhận lệnh thứ hai rồi đóng không trả lời: in lệnh đầu, thoát mã 0"""
    cli, conn = start(ctx, "WHOAMI\nLOGOUT\nQUIT\n")
    step(conn, "WHOAMI", "204 LOGIN FIRST")
    conn.expect_bytes(b"LOGOUT\n", timeout=1.5)
    conn.close()
    finish(cli, ["* " + GREET, "WHOAMI -> 204 LOGIN FIRST"])


# ---------------- stress ----------------

@group("stress")
@timeout(15)
def test_500_commands(ctx):
    """500 lệnh ngẫu nhiên (cả dòng trống và chú thích xen kẽ), phản hồi ddạng 'R<i>'"""
    cmds, script = [], []
    for i in range(500):
        k = ctx.rng.random()
        if k < 0.1:
            script.append("")
        elif k < 0.2:
            script.append("# ghi chu " + str(i))
        else:
            c = "".join(ctx.rng.choice("abcXYZ019 .-_") for _ in range(ctx.rng.randint(1, 60))).rstrip() or "x"
            if c.startswith("#") or c == "QUIT":
                c = "z" + c
            cmds.append(c)
            script.append(c)
    cli, conn = start(ctx, "".join(x + "\n" for x in script))
    lines = ["* " + GREET]
    for i, c in enumerate(cmds):
        step(conn, c, f"R{i}")
        lines.append(f"{c} -> R{i}")
    conn.expect_closed(timeout=2)
    finish(cli, lines)
