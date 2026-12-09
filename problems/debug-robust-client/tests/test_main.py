# Thiết kế: docs/TEST-DESIGN.md. Bộ chấm đóng vai kho PUT/GET; client của bài nộp đọc một tệp, PUT, GET lại rồi ghi ra stdout.
import os
import socket
import time

from njlib import WA, Fail, cases, group, sample, timeout

NAME = "tep.bin"


def put_file(ctx, data, name="input.bin"):
    path = os.path.join(ctx.workdir, name)
    with open(path, "wb") as fh:
        fh.write(data)
    os.chmod(path, 0o644)
    return name


def raw_stdout(cli):
    with open(os.path.join(cli.workdir, ".stdout"), "rb") as fh:
        return fh.read()


def start(ctx, data, name=NAME):
    f = put_file(ctx, data)
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port, name, f)
    conn = srv.accept()
    return cli, conn


def serve_put(conn, data, name=NAME, reply=b"200 OK\n"):
    conn.expect_bytes(b"PUT %s %d\n" % (name.encode(), len(data)) + data, timeout=3)
    conn.send(reply)


def serve_get_quit(conn, data, name=NAME, how=None, rng=None):
    conn.expect_bytes(b"GET %s\n" % name.encode(), timeout=1.5)
    payload = b"200 %d\n" % len(data) + data
    if how == "bytes":
        conn.send_slowly(payload, chunk=1, delay=0.0005)
    elif how == "chunks":
        conn.send_chunks(payload, rng, 1, 700, delay=0)
    else:
        conn.send(payload)
    conn.expect_bytes(b"QUIT\n", timeout=3)
    conn.send(b"200 BYE\n")


def finish(cli, data):
    code = cli.wait(timeout=3.0)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0, nhận được {code}")
    out = raw_stdout(cli)
    if out != data:
        raise Fail(WA, f"stdout phải đúng bằng dữ liệu GET về ({len(data)} byte), nhận {len(out)} byte: {out[:60]!r}")


def roundtrip(ctx, data, how=None):
    cli, conn = start(ctx, data)
    serve_put(conn, data)
    serve_get_quit(conn, data, how=how, rng=ctx.rng)
    finish(cli, data)


@sample
def test_text(ctx):
    """Tệp 'xin chao\\n': PUT đúng, GET về in ra stdout, QUIT, thoát mã 0"""
    roundtrip(ctx, b"xin chao\n")


@sample
def test_empty_file(ctx):
    """Tệp rỗng: 'PUT tep.bin 0\\n' (không có byte dữ liệu), GET trả '200 0\\n', stdout rỗng"""
    roundtrip(ctx, b"")


# ---------------- basic ----------------

@group("basic")
def test_all_byte_values(ctx):
    """Đủ 256 giá trị byte (kể cả 0x00, '\\n', '\\r') lặp lại 4 lần"""
    roundtrip(ctx, bytes(range(256)) * 4)


@group("basic")
def test_data_that_looks_like_commands(ctx):
    """Dữ liệu chứa các dòng trông như lệnh: client không được hiểu hay tách chúng"""
    roundtrip(ctx, b"GET tep.bin\nQUIT\n200 OK\nPUT x 3\nabc")


@group("basic")
def test_name_is_argument(ctx):
    """Tên khoá lấy từ tham số dòng lệnh thứ ba"""
    data = b"du lieu rieng"
    f = put_file(ctx, data)
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port, "Abc-1.x_9", f)
    conn = srv.accept()
    serve_put(conn, data, name="Abc-1.x_9")
    serve_get_quit(conn, data, name="Abc-1.x_9")
    finish(cli, data)


@group("basic")
def test_sends_nothing_after_quit(ctx):
    """Sau QUIT không gửi thêm gì và đóng kết nối"""
    data = b"abc"
    cli, conn = start(ctx, data)
    serve_put(conn, data)
    serve_get_quit(conn, data)
    conn.expect_closed(timeout=1.5)
    finish(cli, data)


# ---------------- edge ----------------

@group("edge")
@cases((1,), (1023,), (1024,), (1025,), (4095,), (4096,), (4097,), (8192,), (65535,), (65536,), title="Tệp {0} byte")
def test_sizes(ctx, n):
    roundtrip(ctx, bytes(ctx.rng.randrange(256) for _ in range(n)))


@group("edge")
def test_file_too_big(ctx):
    """Tệp 65537 byte (quá giới hạn): báo lỗi, thoát mã khác 0, KHÔNG kết nối tới server"""
    f = put_file(ctx, b"x" * 65537)
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port, NAME, f)
    code = cli.wait(timeout=3)
    if code == 0:
        raise Fail(WA, "tệp quá lớn: client phải thoát mã khác 0")
    try:
        srv.accept(timeout=0.3)
    except Exception:
        return
    raise Fail(WA, "tệp quá lớn: client không được kết nối tới server")


@group("edge")
def test_file_missing(ctx):
    """Tệp không tồn tại: báo lỗi, thoát mã khác 0, KHÔNG kết nối tới server"""
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port, NAME, "khong-co-tep.bin")
    code = cli.wait(timeout=3)
    if code == 0:
        raise Fail(WA, "tệp không có: client phải thoát mã khác 0")
    try:
        srv.accept(timeout=0.3)
    except Exception:
        return
    raise Fail(WA, "tệp không có: client không được kết nối tới server")


# ---------------- stream ----------------

@group("stream")
def test_reply_byte_by_byte(ctx):
    """Phản hồi GET (dòng đầu và dữ liệu) đến từng byte một"""
    roundtrip(ctx, b"mot hai ba\x00bon nam\n", how="bytes")


@group("stream")
@timeout(10)
def test_reply_random_chunks(ctx):
    """20000 byte dữ liệu về theo mảnh ngẫu nhiên 1-700 byte"""
    roundtrip(ctx, bytes(ctx.rng.randrange(256) for _ in range(20000)), how="chunks")


@group("stream")
def test_header_and_body_in_one_send(ctx):
    """Dòng '200 n' và toàn bộ dữ liệu đến trong cùng một lần gửi (kèm cả '200 BYE' không được đọc sớm)"""
    data = b"dong goi chung"
    cli, conn = start(ctx, data)
    serve_put(conn, data)
    conn.expect_bytes(b"GET %s\n" % NAME.encode(), timeout=1.5)
    conn.send(b"200 %d\n" % len(data) + data)
    conn.expect_bytes(b"QUIT\n", timeout=3)
    conn.send(b"200 BYE\n")
    finish(cli, data)


@group("stream")
def test_put_reply_late(ctx):
    """'200 OK' của PUT đến chậm 0.3 giây: client chưa được gửi GET"""
    data = b"cho 200 OK"
    cli, conn = start(ctx, data)
    conn.expect_bytes(b"PUT %s %d\n" % (NAME.encode(), len(data)) + data, timeout=3)
    conn.expect_silence(0.3)
    conn.send(b"200 OK\n")
    serve_get_quit(conn, data)
    finish(cli, data)


# ---------------- robust ----------------

@group("robust")
@cases((b"409 STORAGE_FULL\n",), (b"400 BAD_REQUEST\n",), (b"500 LOI\n",), title="PUT bị từ chối ({0!r}): thoát mã khác 0, không gửi GET")
def test_put_rejected(ctx, reply):
    data = b"bi tu choi"
    cli, conn = start(ctx, data)
    serve_put(conn, data, reply=reply)
    conn.expect_silence(0.3)
    code = cli.wait(timeout=3)
    if code == 0:
        raise Fail(WA, "PUT bị từ chối: client phải thoát mã khác 0")


@group("robust")
def test_get_not_found(ctx):
    """GET trả 404: thoát mã khác 0"""
    data = b"abc"
    cli, conn = start(ctx, data)
    serve_put(conn, data)
    conn.expect_bytes(b"GET %s\n" % NAME.encode(), timeout=1.5)
    conn.send(b"404 NOT_FOUND\n")
    code = cli.wait(timeout=3)
    if code == 0:
        raise Fail(WA, "GET lỗi: client phải thoát mã khác 0")


@group("robust")
def test_server_closes_mid_body(ctx):
    """Server đóng kết nối khi mới gửi nửa dữ liệu: thoát mã khác 0, không treo"""
    data = bytes(range(200))
    cli, conn = start(ctx, data)
    serve_put(conn, data)
    conn.expect_bytes(b"GET %s\n" % NAME.encode(), timeout=1.5)
    conn.send(b"200 200\n" + data[:100])
    time.sleep(0.1)
    conn.close()
    code = cli.wait(timeout=3)
    if code == 0:
        raise Fail(WA, "dữ liệu về chưa đủ mà server đã đóng: client phải thoát mã khác 0")


@group("robust")
def test_connection_refused(ctx):
    """Server không mở cổng: báo lỗi, thoát mã khác 0"""
    f = put_file(ctx, b"abc")
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    cli = ctx.run_client("127.0.0.1", port, NAME, f)
    if cli.wait(timeout=3) == 0:
        raise Fail(WA, "không kết nối được: client phải thoát mã khác 0")


# ---------------- stress ----------------

@group("stress")
@timeout(15)
def test_max_file_random_chunks(ctx):
    """65536 byte ngẫu nhiên; dữ liệu về cắt thành mảnh 1-700 byte"""
    roundtrip(ctx, bytes(ctx.rng.randrange(256) for _ in range(65536)), how="chunks")


@group("stress")
@timeout(15)
def test_max_file_binary_zero_heavy(ctx):
    """65536 byte, phần lớn là 0x00 và '\\n'"""
    roundtrip(ctx, bytes(ctx.rng.choice([0, 0, 0, 10, 13, 255]) for _ in range(65536)))
