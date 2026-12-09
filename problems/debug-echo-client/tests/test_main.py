# Thiết kế: docs/TEST-DESIGN.md. Bộ chấm đóng vai server echo; client của bài nộp đọc stdin, gửi từng dòng, in phản hồi.
import socket
import time

from njlib import WA, Fail, cases, group, sample, timeout


def start(ctx):
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port)
    conn = srv.accept()
    return cli, conn


def echo_line(cli, conn, text, slow=False):
    """Gõ một dòng vào stdin; server phải nhận ĐÚNG text + '\\n', rồi echo lại."""
    cli.write(text + "\n")
    conn.expect_bytes((text + "\n").encode(), timeout=1.5)
    if slow:
        conn.send_slowly(text + "\n", chunk=1, delay=0.003)
    else:
        conn.send(text + "\n")


def finish(ctx, cli, conn, want_lines):
    """Hết stdin: client đóng kết nối, thoát mã 0, stdout đúng bằng các dòng đã echo."""
    cli.close_stdin()
    conn.expect_closed(timeout=1.5)
    code = cli.wait(timeout=2.0)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0, nhận được {code}")
    out = cli.stdout()
    want = "".join(x + "\n" for x in want_lines)
    if out != want:
        raise Fail(WA, f"stdout mong đợi {want!r:.300}, nhận được {out!r:.300}")


@sample
def test_one_line(ctx):
    """Một dòng: server nhận 'xin chao\\n', echo lại, client in đúng một dòng"""
    cli, conn = start(ctx)
    echo_line(cli, conn, "xin chao")
    finish(ctx, cli, conn, ["xin chao"])


@sample
def test_three_lines(ctx):
    """Ba dòng liên tiếp, mỗi dòng gửi rồi đợi echo"""
    cli, conn = start(ctx)
    lines = ["mot", "hai hai", "ba, ba, ba!"]
    for ln in lines:
        echo_line(cli, conn, ln)
    finish(ctx, cli, conn, lines)


# ---------------- basic ----------------

@group("basic")
def test_blank_line(ctx):
    """Dòng trống: server nhận đúng '\\n' (một byte), echo '\\n', client in một dòng trống"""
    cli, conn = start(ctx)
    echo_line(cli, conn, "")
    echo_line(cli, conn, "sau dong trong")
    finish(ctx, cli, conn, ["", "sau dong trong"])


@group("basic")
def test_last_line_without_newline(ctx):
    """Dòng cuối của stdin không có '\\n': client vẫn gửi 'cuoi\\n' (đủ một dòng)"""
    cli, conn = start(ctx)
    cli.write("cuoi")
    cli.close_stdin()
    conn.expect_bytes(b"cuoi\n", timeout=1.5)
    conn.send("cuoi\n")
    code = cli.wait(timeout=2.0)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0, nhận được {code}")
    if cli.stdout() != "cuoi\n":
        raise Fail(WA, f"stdout mong đợi 'cuoi\\n', nhận được {cli.stdout()!r:.200}")


@group("basic")
def test_empty_stdin(ctx):
    """stdin rỗng: client không gửi gì, đóng kết nối, thoát mã 0, stdout rỗng"""
    cli, conn = start(ctx)
    finish(ctx, cli, conn, [])


@group("basic")
def test_nothing_sent_before_input(ctx):
    """Client chưa có dòng nào từ stdin thì không được gửi gì cho server"""
    cli, conn = start(ctx)
    conn.expect_silence(0.4)
    echo_line(cli, conn, "bay gio moi gui")
    finish(ctx, cli, conn, ["bay gio moi gui"])


@group("basic")
def test_100_lines_in_a_row(ctx):
    """100 lượt gửi-nhận liên tiếp trên một kết nối"""
    cli, conn = start(ctx)
    lines = [f"tin nhan {i}" for i in range(100)]
    for ln in lines:
        echo_line(cli, conn, ln)
    finish(ctx, cli, conn, lines)


@group("basic")
def test_all_lines_in_stdin_at_once(ctx):
    """Cả 50 dòng đã nằm sẵn trong stdin: client vẫn gửi từng dòng, đợi echo rồi mới gửi dòng kế"""
    cli, conn = start(ctx)
    lines = [f"dong {i}" for i in range(50)]
    cli.write("".join(x + "\n" for x in lines))
    for ln in lines:
        conn.expect_bytes((ln + "\n").encode(), timeout=1.5)
        conn.expect_silence(0.01)   # chưa echo thì client chưa được gửi dòng kế
        conn.send(ln + "\n")
    finish(ctx, cli, conn, lines)


# ---------------- edge ----------------

@group("edge")
@cases((1,), (2,), (63,), (64,), (999,), (1000,), title="Dòng dài {0} byte")
def test_line_length(ctx, n):
    cli, conn = start(ctx)
    ln = ("ab" * 600)[:n]
    echo_line(cli, conn, ln)
    finish(ctx, cli, conn, [ln])


@group("edge")
def test_whitespace_and_punctuation(ctx):
    """Dấu cách đầu/cuối, tab, dấu câu, '%' và '\\\\': giữ nguyên từng byte, không bị định dạng"""
    cli, conn = start(ctx)
    lines = ["  hai dau cach  ", "tab\tgiua", "100% %s %d %n", "a\\nb", "<>&\"'", " "]
    for ln in lines:
        echo_line(cli, conn, ln)
    finish(ctx, cli, conn, lines)


@group("edge")
def test_exactly_one_newline_sent(ctx):
    """Mỗi dòng gửi đúng MỘT '\\n' (không '\\n\\n', không '\\r\\n')"""
    cli, conn = start(ctx)
    cli.write("abc\n")
    conn.expect_bytes(b"abc\n", timeout=1.5)
    conn.expect_silence(0.3)
    conn.send("abc\n")
    finish(ctx, cli, conn, ["abc"])


# ---------------- stream ----------------

@group("stream")
def test_echo_byte_by_byte(ctx):
    """Phản hồi echo đến từng byte một: client phải ghép đủ một dòng rồi mới in"""
    cli, conn = start(ctx)
    echo_line(cli, conn, "tung byte mot", slow=True)
    echo_line(cli, conn, "dong hai", slow=True)
    finish(ctx, cli, conn, ["tung byte mot", "dong hai"])


@group("stream")
def test_echo_split_in_two(ctx):
    """Echo bị cắt đôi, nửa sau đến muộn 0.2 giây"""
    cli, conn = start(ctx)
    cli.write("nua dau nua sau\n")
    conn.expect_bytes(b"nua dau nua sau\n", timeout=1.5)
    conn.send("nua dau")
    time.sleep(0.2)
    conn.send(" nua sau\n")
    finish(ctx, cli, conn, ["nua dau nua sau"])


@group("stream")
def test_echo_newline_arrives_alone(ctx):
    """Phần chữ của echo đến trước, dấu '\\n' đến sau cùng một mình"""
    cli, conn = start(ctx)
    cli.write("xuong dong\n")
    conn.expect_bytes(b"xuong dong\n", timeout=1.5)
    conn.send("xuong dong")
    time.sleep(0.15)
    conn.send("\n")
    finish(ctx, cli, conn, ["xuong dong"])


@group("stream")
def test_random_fragments(ctx):
    """30 dòng, mỗi echo cắt thành mảnh ngẫu nhiên 1–5 byte"""
    cli, conn = start(ctx)
    lines = ["".join(ctx.rng.choice("abcxyz 019") for _ in range(ctx.rng.randint(1, 40))) for _ in range(30)]
    for ln in lines:
        cli.write(ln + "\n")
        conn.expect_bytes((ln + "\n").encode(), timeout=1.5)
        conn.send_chunks((ln + "\n").encode(), ctx.rng, 1, 5, delay=0.001)
    finish(ctx, cli, conn, lines)


@group("stream")
def test_slow_server(ctx):
    """Server echo chậm 0.3 giây: client chờ được, không bỏ cuộc và không gửi dòng kế sớm"""
    cli, conn = start(ctx)
    cli.write("cham\nnhanh\n")
    conn.expect_bytes(b"cham\n", timeout=1.5)
    conn.expect_silence(0.3)
    conn.send("cham\n")
    conn.expect_bytes(b"nhanh\n", timeout=1.5)
    conn.send("nhanh\n")
    finish(ctx, cli, conn, ["cham", "nhanh"])


# ---------------- robust ----------------

@group("robust")
def test_connection_refused(ctx):
    """Server không mở cổng: client báo lỗi và thoát với mã khác 0 (không chạy tiếp để xử lý stdin)"""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    cli = ctx.run_client("127.0.0.1", port)
    cli.write("co ai khong\n")   # nếu client cứ chạy tiếp sau khi connect lỗi thì sẽ xử lý dòng này
    cli.close_stdin()
    code = cli.wait(timeout=3)
    if code <= 0:
        raise Fail(WA, f"không kết nối được mà client thoát mã {code}: phải thoát mã dương khác 0")


@group("robust")
def test_server_closes_before_echo(ctx):
    """Server nhận dòng rồi đóng kết nối mà không echo: client thoát mã 0, không in gì"""
    cli, conn = start(ctx)
    cli.write("se bi bo roi\n")
    conn.expect_bytes(b"se bi bo roi\n", timeout=1.5)
    conn.close()
    code = cli.wait(timeout=2.0)
    if code != 0:
        raise Fail(WA, f"server đóng kết nối: client phải thoát mã 0, nhận được {code}")
    if cli.stdout() != "":
        raise Fail(WA, f"chưa có dòng echo nào thì không in gì, nhận được {cli.stdout()!r:.100}")


@group("robust")
def test_server_closes_mid_echo(ctx):
    """Server gửi nửa dòng echo rồi đóng: dòng dở không được in, client thoát mã 0"""
    cli, conn = start(ctx)
    cli.write("abcdef\n")
    conn.expect_bytes(b"abcdef\n", timeout=1.5)
    conn.send("abc")
    time.sleep(0.1)
    conn.close()
    code = cli.wait(timeout=2.0)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0, nhận được {code}")
    if cli.stdout() != "":
        raise Fail(WA, f"dòng echo chưa đủ thì không được in, nhận được {cli.stdout()!r:.100}")


@group("robust")
def test_server_closes_after_three_lines(ctx):
    """Server echo 3 dòng rồi đóng trong khi stdin còn dòng nữa: in đủ 3 dòng, thoát mã 0"""
    cli, conn = start(ctx)
    for ln in ["a", "b", "c"]:
        echo_line(cli, conn, ln)
    cli.write("d\n")
    conn.close()
    code = cli.wait(timeout=2.0)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0, nhận được {code}")
    if cli.stdout() != "a\nb\nc\n":
        raise Fail(WA, f"stdout mong đợi 'a\\nb\\nc\\n', nhận được {cli.stdout()!r:.200}")


@group("robust")
def test_no_extra_data_at_eof(ctx):
    """Hết stdin: client đóng kết nối và không gửi thêm byte nào"""
    cli, conn = start(ctx)
    echo_line(cli, conn, "chi mot dong")
    cli.close_stdin()
    conn.expect_closed(timeout=1.5)   # không có dữ liệu thừa trước khi đóng
    if cli.wait(timeout=2.0) != 0:
        raise Fail(WA, "client phải thoát mã 0")


# ---------------- stress ----------------

@group("stress")
@timeout(20)
def test_random_800_lines(ctx):
    """800 dòng ngẫu nhiên (độ dài 0–200), mỗi dòng đúng một lượt gửi-nhận"""
    cli, conn = start(ctx)
    alpha = "abcdefghijklmnopqrstuvwxyz ABC0123456789.,;:!?-_%\t"
    lines = ["".join(ctx.rng.choice(alpha) for _ in range(ctx.rng.randint(0, 200))) for _ in range(800)]
    for ln in lines:
        echo_line(cli, conn, ln)
    finish(ctx, cli, conn, lines)


@group("stress")
@timeout(20)
def test_big_batch_stdin(ctx):
    """2000 dòng ngắn nằm sẵn trong stdin, server echo lần lượt"""
    cli, conn = start(ctx)
    lines = [f"d{i}" for i in range(2000)]
    cli.write("".join(x + "\n" for x in lines))
    for ln in lines:
        conn.expect_bytes((ln + "\n").encode(), timeout=2.0)
        conn.send(ln + "\n")
    finish(ctx, cli, conn, lines)
