import socket
import time

from njlib import Fail, WA, cases, group, sample, timeout


def start(ctx):
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port)
    return cli, srv.accept()


@sample
def test_receive_while_stdin_idle(ctx):
    """Server gửi tin khi stdin im lặng: tin phải hiện ra stdout ngay"""
    cli, conn = start(ctx)
    conn.send("an: xin chao\n")
    cli.expect_stdout("an: xin chao\n", timeout=1.0)
    conn.send("an: tin thu hai\n")
    out = cli.expect_stdout("tin thu hai\n", timeout=1.0)
    if out != "an: xin chao\nan: tin thu hai\n":
        raise Fail(WA, f"stdout phải đúng bằng dữ liệu server gửi, nhận được {out!r}")


@sample
def test_send_while_server_idle(ctx):
    """Gõ vào stdin khi server im lặng: dòng phải đến server ngay"""
    cli, conn = start(ctx)
    for line in ["dong 1", "dong 2 co dau cach", "dong 3"]:
        cli.write(line + "\n")
        conn.expect_line(line, timeout=0.7)


@sample
def test_stdin_eof_closes(ctx):
    """stdin EOF: client đóng kết nối (server thấy EOF) và thoát mã 0"""
    cli, conn = start(ctx)
    cli.write("lenh cuoi\n")
    conn.expect_line("lenh cuoi")
    cli.close_stdin()
    conn.expect_closed(timeout=1.5, allow_data=True)
    code = cli.wait(timeout=1.5)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0, nhận được {code}")


@group("basic")
def test_server_speaks_first(ctx):
    """Server nói trước, người dùng gõ sau, rồi server nói tiếp: không bên nào bị chặn"""
    cli, conn = start(ctx)
    conn.send("chao ban\n")
    cli.expect_stdout("chao ban\n", timeout=1.0)
    cli.write("chao server\n")
    conn.expect_line("chao server", timeout=0.7)
    conn.send("ok\n")
    out = cli.expect_stdout("ok\n", timeout=1.0)
    if out != "chao ban\nok\n":
        raise Fail(WA, f"stdout phải là 'chao ban\\nok\\n', nhận được {out!r}")


@group("basic")
def test_partial_line(ctx):
    """Tin dở dòng (chưa có '\\n') cũng phải hiện ra stdout ngay"""
    cli, conn = start(ctx)
    conn.send("chua het dong")
    cli.expect_stdout("chua het dong", timeout=1.0)
    conn.send(" ... xong\n")
    cli.expect_stdout("xong\n", timeout=1.0)


@group("concurrency")
def test_interleaved(ctx):
    """Hai chiều xen kẽ nhiều lượt"""
    cli, conn = start(ctx)
    expect = ""
    for i in range(10):
        cli.write(f"gui {i}\n")
        conn.expect_line(f"gui {i}", timeout=0.7)
        msg = f"nhan {i}\n"
        conn.send(msg)
        expect += msg
        cli.expect_stdout(msg, timeout=0.7)
    out = cli.stdout()
    if out != expect:
        raise Fail(WA, f"stdout mong đợi {expect!r}, nhận được {out!r}")


@group("concurrency")
def test_burst_both_ways(ctx):
    """Cả hai bên gửi liền một loạt dòng: không mất dòng nào, stdout không lẫn gì của stdin"""
    cli, conn = start(ctx)
    to_client = "".join(f"s{i:03d} noi dung\n" for i in range(200))
    conn.send(to_client)
    for i in range(50):
        cli.write(f"c{i:03d}\n")
    for i in range(50):
        conn.expect_line(f"c{i:03d}", timeout=1.0)
    cli.expect_stdout("s199 noi dung\n", timeout=1.5)
    out = cli.stdout()
    if out != to_client:
        raise Fail(WA, f"stdout có {len(out)} byte, mong đợi {len(to_client)} byte (hoặc nội dung khác)")


@group("edge")
def test_server_closes(ctx):
    """Server đóng kết nối khi stdin còn mở: client thoát mã 0"""
    cli, conn = start(ctx)
    conn.send("tam biet\n")
    conn.close()
    cli.expect_stdout("tam biet\n", timeout=1.0)
    code = cli.wait(timeout=1.5)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0 khi server đóng, nhận được {code}")


@group("edge")
def test_stdin_eof_immediately(ctx):
    """stdin rỗng: client đóng kết nối ngay và thoát mã 0"""
    cli, conn = start(ctx)
    cli.close_stdin()
    conn.expect_closed(timeout=1.5)
    if cli.wait(timeout=1.5) != 0:
        raise Fail(WA, "client phải thoát mã 0")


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
def test_server_closes_while_typing(ctx):
    """Server đóng trong lúc stdin vẫn đổ dữ liệu: client thoát mã 0, không chết vì SIGPIPE"""
    cli, conn = start(ctx)
    conn.close()
    for i in range(50):
        try:
            cli.write(f"go tiep {i}\n" * 50)
        except Fail:
            break
        time.sleep(0.005)
    code = cli.wait(timeout=2)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0 khi server đóng, nhận {code}" + (" (bị SIGPIPE?)" if code and code < 0 else ""))


@group("stress")
@timeout(10)
def test_bulk_stdin(ctx):
    """stdin đổ 150 KB một lúc: server nhận đủ, đúng thứ tự, không mất byte"""
    cli, conn = start(ctx)
    payload = "".join(f"{i:05d} " + "x" * (i % 40) + "\n" for i in range(3000))
    cli.write(payload)
    cli.close_stdin()
    data = conn.recv_all_until_close(timeout=5)
    if data != payload.encode():
        raise Fail(WA, f"server nhận {len(data)} byte, mong đợi {len(payload)} byte (hoặc nội dung khác)")
    if cli.wait(timeout=2) != 0:
        raise Fail(WA, "client phải thoát mã 0")
