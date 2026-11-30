import os
import socket
import time

from njlib import Fail, WA, cases, group, sample, timeout


def start(ctx):
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port)
    return cli, srv.accept()


def raw_stdout(cli):
    return open(os.path.join(cli.workdir, ".stdout"), "rb").read()


def check_exit0(cli, why):
    code = cli.wait(timeout=1.5)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0 {why}, nhận được {code}")


@sample
def test_print_and_exit(ctx):
    """Server gửi hai dòng rồi đóng: stdout đúng hai dòng đó, client thoát mã 0"""
    cli, conn = start(ctx)
    conn.send("xin chao\nban khoe khong\n")
    conn.close()
    check_exit0(cli, "khi server đóng")
    out = cli.stdout()
    if out != "xin chao\nban khoe khong\n":
        raise Fail(WA, f"stdout mong đợi 'xin chao\\nban khoe khong\\n', nhận được {out!r}")


@sample
def test_print_while_connected(ctx):
    """Server gửi tin khi chưa đóng: tin hiện ra stdout ngay (không đợi EOF, không đợi stdin)"""
    cli, conn = start(ctx)
    conn.send("tin thu nhat\n")
    cli.expect_stdout("tin thu nhat\n", timeout=1.0)
    conn.send("tin thu hai\n")
    out = cli.expect_stdout("tin thu hai\n", timeout=1.0)
    if out != "tin thu nhat\ntin thu hai\n":
        raise Fail(WA, f"stdout phải đúng bằng dữ liệu server gửi, nhận được {out!r}")


@sample
def test_partial_line(ctx):
    """Tin dở dòng (chưa có '\\n') cũng phải hiện ra ngay"""
    cli, conn = start(ctx)
    conn.send("chua het dong")
    cli.expect_stdout("chua het dong", timeout=1.0)
    conn.send(" ... xong\n")
    cli.expect_stdout("xong\n", timeout=1.0)


@group("basic")
def test_server_sends_nothing(ctx):
    """Server đóng ngay mà không gửi gì: stdout rỗng, thoát mã 0"""
    cli, conn = start(ctx)
    conn.close()
    check_exit0(cli, "khi server đóng")
    out = raw_stdout(cli)
    if out != b"":
        raise Fail(WA, f"stdout phải rỗng, nhận được {out!r}")


@group("stream")
def test_bytewise(ctx):
    """Server gửi từng byte có độ trễ: client in từng phần ngay khi tới"""
    cli, conn = start(ctx)
    conn.send_slowly("tung byte mot", chunk=1, delay=0.02)
    cli.expect_stdout("tung byte mot", timeout=1.0)
    conn.close()
    check_exit0(cli, "khi server đóng")


@group("edge")
def test_binary(ctx):
    """Byte 0x00 và dữ liệu không có '\\n' đi qua nguyên vẹn"""
    cli, conn = start(ctx)
    conn.send(b"a\x00b\x00\x00c")
    conn.close()
    check_exit0(cli, "khi server đóng")
    out = raw_stdout(cli)
    if out != b"a\x00b\x00\x00c":
        raise Fail(WA, f"stdout phải đúng từng byte server gửi, nhận {out!r}")


@group("edge")
def test_long_line(ctx):
    """Một dòng dài 20 KB (dài hơn bộ đệm 4096) không bị cắt hay lặp"""
    cli, conn = start(ctx)
    blob = ("L" * 20000 + "\n").encode()
    conn.send(blob)
    conn.close()
    check_exit0(cli, "khi server đóng")
    out = raw_stdout(cli)
    if out != blob:
        raise Fail(WA, f"stdout có {len(out)} byte, mong đợi {len(blob)} byte (hoặc nội dung khác)")


@group("edge")
def test_connection_refused(ctx):
    """Server không mở cổng: client báo lỗi và thoát mã khác 0"""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    cli = ctx.run_client("127.0.0.1", port)
    if cli.wait(timeout=2) == 0:
        raise Fail(WA, "client phải thoát với mã khác 0 khi không kết nối được")


@group("robust")
def test_server_reset(ctx):
    """Server mất kết nối đột ngột (RST): client thoát mã 0, không lặp vô hạn"""
    cli, conn = start(ctx)
    conn.send("truoc khi mat\n")
    cli.expect_stdout("truoc khi mat\n")
    conn.reset()
    check_exit0(cli, "khi server bị reset (recv trả -1)")


@group("stress")
@timeout(12)
def test_flood(ctx):
    """Server dồn 2 MB một lúc rồi đóng: không mất byte"""
    cli, conn = start(ctx)
    blob = b"".join(b"%06d" % i + b"m" * 94 + b"\n" for i in range(20000))
    conn.send(blob)
    conn.close()
    cli.wait(timeout=6)
    out = raw_stdout(cli)
    if out != blob:
        raise Fail(WA, f"stdout có {len(out)} byte, mong đợi {len(blob)}")


@group("basic")
def test_client_sends_nothing(ctx):
    """Client chỉ nhận: không được gửi bất cứ gì cho server"""
    cli, conn = start(ctx)
    conn.send("tin cua server\n")
    cli.expect_stdout("tin cua server\n", timeout=1.0)
    conn.expect_silence(0.4)
    conn.close()
    check_exit0(cli, "khi server đóng")


@group("robust")
def test_reset_immediately(ctx):
    """Server RST ngay khi vừa kết nối, chưa gửi gì: client thoát mã 0, stdout rỗng"""
    cli, conn = start(ctx)
    conn.reset()
    check_exit0(cli, "khi server bị reset")
    if raw_stdout(cli) != b"":
        raise Fail(WA, f"stdout phải rỗng, nhận {raw_stdout(cli)!r}")
