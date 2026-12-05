# Thiết kế: docs/TEST-DESIGN.md. Client hai luồng (đọc bàn phím / nhận từ server), cùng giao thức chuyển byte với chat-client.
import os
import socket
import time

from njlib import WA, Fail, group, sample, timeout


def start(ctx):
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port)
    return cli, srv.accept()


def raw_stdout(cli):
    with open(os.path.join(cli.workdir, ".stdout"), "rb") as fh:
        return fh.read()


def wait_stdout_bytes(cli, n, timeout=1.0):
    deadline = time.monotonic() + timeout
    out = raw_stdout(cli)
    while len(out) < n and time.monotonic() < deadline:
        time.sleep(0.02)
        out = raw_stdout(cli)
    return out


def thread_count(cli):
    try:
        return len(os.listdir(f"/proc/{cli.proc.pid}/task"))
    except OSError:
        raise Fail(WA, "không đọc được số luồng của client (client đã thoát?)")


def cpu_seconds(pid):
    with open(f"/proc/{pid}/stat") as fh:
        f = fh.read().rsplit(")", 1)[1].split()
    return (int(f[11]) + int(f[12])) / os.sysconf("SC_CLK_TCK")


# ---------------- sample ----------------

@sample
def test_receive_while_stdin_idle(ctx):
    """Server gửi tin khi stdin im lặng: tin phải hiện ra stdout ngay"""
    cli, conn = start(ctx)
    conn.send("abc: xin chao\n")
    cli.expect_stdout("abc: xin chao\n", timeout=1.0)
    conn.send("abc: tin thu hai\n")
    out = cli.expect_stdout("tin thu hai\n", timeout=1.0)
    if out != "abc: xin chao\nabc: tin thu hai\n":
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


# ---------------- basic ----------------

@group("basic")
def test_server_closes_while_stdin_idle(ctx):
    """Server đóng kết nối trong lúc stdin vẫn mở và im lặng: CẢ chương trình phải thoát mã 0 (luồng phụ phải gọi exit)"""
    cli, conn = start(ctx)
    conn.send("tam biet\n")
    cli.expect_stdout("tam biet\n", timeout=1.0)
    conn.close()
    code = cli.wait(timeout=1.5)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0 khi server đóng, nhận được {code}")
    if raw_stdout(cli) != b"tam biet\n":
        raise Fail(WA, f"stdout phải đúng là dữ liệu server gửi, nhận {raw_stdout(cli)!r}")


@group("basic")
def test_server_closes_immediately(ctx):
    """Server đóng ngay khi client vừa kết nối, chưa gửi gì: client thoát mã 0 (stdin còn mở)"""
    cli, conn = start(ctx)
    conn.close()
    code = cli.wait(timeout=1.5)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0, nhận được {code}")


@group("basic")
def test_exactly_two_threads(ctx):
    """Sau khi kết nối, tiến trình có đúng 2 luồng (luồng chính đọc bàn phím + một luồng nhận)"""
    cli, conn = start(ctx)
    cli.write("a\n")
    conn.expect_line("a", timeout=0.7)
    conn.send("b\n")
    cli.expect_stdout("b\n", timeout=0.7)
    n = thread_count(cli)
    if n != 2:
        raise Fail(WA, f"client có {n} luồng, mong đợi đúng 2")


@group("basic")
def test_client_sends_nothing_by_itself(ctx):
    """Client không tự gửi byte nào (không in lời chào, không gửi '\\n' thừa) khi chưa có dữ liệu từ stdin"""
    cli, conn = start(ctx)
    conn.expect_silence(0.5)
    cli.write("x\n")
    conn.expect_bytes(b"x\n", timeout=0.7)
    conn.expect_silence(0.3)


@group("basic")
def test_stdout_only_has_server_data(ctx):
    """stdout chỉ chứa dữ liệu server gửi: không in lời nhắc hay tiền tố nào"""
    cli, conn = start(ctx)
    cli.write("ping\n")
    conn.expect_line("ping", timeout=0.7)
    conn.send("pong\n")
    cli.expect_stdout("pong\n", timeout=0.7)
    time.sleep(0.2)
    if raw_stdout(cli) != b"pong\n":
        raise Fail(WA, f"stdout phải đúng là 'pong\\n', nhận được {raw_stdout(cli)!r}")


# ---------------- edge ----------------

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


@group("edge")
def test_stdin_eof_immediately(ctx):
    """stdin rỗng (EOF ngay): client đóng kết nối và thoát mã 0"""
    cli, conn = start(ctx)
    cli.close_stdin()
    conn.expect_closed(timeout=1.5)
    if cli.wait(timeout=1.5) != 0:
        raise Fail(WA, "client phải thoát mã 0")


@group("edge")
def test_stdin_eof_while_server_still_connected(ctx):
    """Server vẫn mở nhưng im lặng, stdin EOF: client phải thoát (không chờ server) mã 0"""
    cli, conn = start(ctx)
    cli.write("het roi\n")
    conn.expect_line("het roi", timeout=0.7)
    cli.close_stdin()
    code = cli.wait(timeout=1.5)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0 khi stdin EOF, nhận được {code}")
    conn.expect_closed(timeout=1.0, allow_data=True)


@group("edge")
def test_binary_both_ways(ctx):
    """Byte 0x00 và dữ liệu không có '\\n' đi qua cả hai chiều nguyên vẹn"""
    cli, conn = start(ctx)
    conn.send(b"a\x00b\x00\x00c")
    out = wait_stdout_bytes(cli, 6)
    if out != b"a\x00b\x00\x00c":
        raise Fail(WA, f"stdout phải đúng từng byte server gửi, nhận {out!r}")
    cli.write(b"x\x00y\n")
    conn.expect_bytes(b"x\x00y\n", timeout=1.0)


@group("edge")
def test_all_256_byte_values(ctx):
    """Đủ 256 giá trị byte đi theo cả hai chiều"""
    cli, conn = start(ctx)
    blob = bytes(range(256))
    cli.write(blob)
    conn.expect_bytes(blob, timeout=1.0)
    conn.send(blob)
    out = wait_stdout_bytes(cli, 256)
    if out != blob:
        raise Fail(WA, f"stdout nhận {len(out)} byte, nội dung khác dữ liệu server gửi")


@group("edge")
def test_empty_lines_pass_through(ctx):
    """Dòng rỗng ('\\n' đơn độc) cũng được chuyển đi, không bị bỏ qua"""
    cli, conn = start(ctx)
    cli.write("\n\n\n")
    conn.expect_bytes(b"\n\n\n", timeout=1.0)
    conn.send("\n\n")
    wait_stdout_bytes(cli, 2)
    if raw_stdout(cli) != b"\n\n":
        raise Fail(WA, f"stdout phải là hai dòng rỗng, nhận {raw_stdout(cli)!r}")


# ---------------- stream ----------------

@group("stream")
def test_server_sends_bytewise(ctx):
    """Server gửi từng byte có độ trễ: client in ngay từng phần, không đợi đủ dòng"""
    cli, conn = start(ctx)
    conn.send_slowly("tung byte mot", chunk=1, delay=0.02)
    cli.expect_stdout("tung byte mot", timeout=1.0)


@group("stream")
def test_stdin_partial_line(ctx):
    """stdin có nửa dòng (chưa có '\\n'): phần đó cũng phải được gửi ngay"""
    cli, conn = start(ctx)
    cli.write("nua dong")
    conn.expect_bytes(b"nua dong", timeout=1.0)
    cli.write(" con lai\n")
    conn.expect_line(" con lai", timeout=1.0)


@group("stream")
def test_partial_line_from_server_is_printed(ctx):
    """Server gửi nửa dòng (chưa có '\\n'): phải hiện ra ngay (fflush), không giữ trong bộ đệm stdout"""
    cli, conn = start(ctx)
    conn.send("chua het dong")
    cli.expect_stdout("chua het dong", timeout=1.0)


@group("stream")
def test_stdin_burst_of_lines(ctx):
    """100 dòng dồn vào stdin trong một lần ghi: server nhận đủ, đúng thứ tự"""
    cli, conn = start(ctx)
    text = "".join(f"dong so {i}\n" for i in range(100))
    cli.write(text)
    conn.expect_bytes(text.encode(), timeout=2.0)


# ---------------- robust ----------------

@group("robust")
def test_server_reset(ctx):
    """Server mất kết nối đột ngột (RST) khi stdin còn mở: client thoát mã 0 (không treo ở luồng chính)"""
    cli, conn = start(ctx)
    conn.send("truoc khi mat\n")
    cli.expect_stdout("truoc khi mat\n")
    conn.reset()
    code = cli.wait(timeout=1.5)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0 khi server bị reset (recv trả -1), nhận {code}")


@group("robust")
@timeout(8)
def test_no_busy_loop_while_idle(ctx):
    """stdin mở nhưng im lặng, server cũng im lặng 1,5 giây: cả hai luồng phải ngủ, không lặp 100% CPU"""
    cli, conn = start(ctx)
    cli.write("chao\n")
    conn.expect_line("chao")
    before = cpu_seconds(cli.proc.pid)
    time.sleep(1.5)
    used = cpu_seconds(cli.proc.pid) - before
    if used > 0.5:
        raise Fail(WA, f"client dùng {used:.2f}s CPU trong 1,5s chờ: hãy chờ trong read()/recv(), đừng lặp thử liên tục")
    conn.send("van nhan\n")
    cli.expect_stdout("van nhan\n")
    conn.close()
    cli.wait(timeout=1.5)


@group("robust")
def test_server_closes_during_idle_then_no_hang(ctx):
    """Server đóng sau một hồi im lặng: client thoát đúng hạn (luồng chính không bị kẹt ở read)"""
    cli, conn = start(ctx)
    cli.write("a\n")
    conn.expect_line("a", timeout=0.7)
    time.sleep(0.5)
    conn.close()
    start_t = time.monotonic()
    code = cli.wait(timeout=1.5)
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0, nhận được {code}")
    if time.monotonic() - start_t > 1.0:
        raise Fail(WA, "client thoát quá chậm sau khi server đóng")


# ---------------- concurrency ----------------

@group("concurrency")
def test_interleaved(ctx):
    """Hai chiều xen kẽ 10 lượt"""
    cli, conn = start(ctx)
    expect = ""
    for i in range(10):
        cli.write(f"gui {i}\n")
        conn.expect_line(f"gui {i}", timeout=0.7)
        msg = f"nhan {i}\n"
        conn.send(msg)
        expect += msg
        cli.expect_stdout(msg, timeout=0.7)
    if cli.stdout() != expect:
        raise Fail(WA, f"stdout mong đợi {expect!r}, nhận được {cli.stdout()!r}")


@group("concurrency")
def test_server_talks_while_user_types(ctx):
    """Server và người dùng nói cùng lúc: tin server hiện ra giữa lúc đang gõ dở một dòng, và dòng gõ dở vẫn gửi đúng"""
    cli, conn = start(ctx)
    cli.write("dang go do")
    conn.expect_bytes(b"dang go do", timeout=0.7)
    conn.send("xen ngang\n")
    cli.expect_stdout("xen ngang\n", timeout=0.7)
    cli.write(" xong\n")
    conn.expect_line(" xong", timeout=0.7)


# ---------------- stress ----------------

@group("stress")
@timeout(12)
def test_both_sides_at_once(ctx):
    """Server và stdin cùng gửi dữ liệu lớn, không mất byte và không kẹt (hai luồng chạy song song thật sự)"""
    cli, conn = start(ctx)
    to_server = "".join(f"c{i:05d} " + "x" * (i % 60) + "\n" for i in range(3000))
    to_client = "".join(f"s{i:05d} " + "y" * (i % 70) + "\n" for i in range(3000))
    conn.send(to_client)
    cli.write(to_server)
    got = b""
    deadline = time.monotonic() + 5
    while len(got) < len(to_server) and time.monotonic() < deadline:
        conn._fill(deadline)
        got, conn.buf = got + conn.buf, b""
        if conn.eof:
            break
    if got != to_server.encode():
        raise Fail(WA, f"server nhận {len(got)} byte, mong đợi {len(to_server)} byte (hoặc nội dung khác)")
    cli.expect_stdout(to_client[-20:], timeout=2)
    conn.close()
    cli.wait(timeout=2)
    out = cli.stdout()
    if out != to_client:
        raise Fail(WA, f"stdout có {len(out)} byte, mong đợi {len(to_client)} byte (hoặc nội dung khác)")


@group("stress")
@timeout(12)
def test_flood_from_server(ctx):
    """Server dồn 2 MB rồi đóng, stdin im lặng: stdout có đủ 2 MB đúng thứ tự, rồi client thoát mã 0"""
    cli, conn = start(ctx)
    blob = b"".join(b"%06d" % i + b"m" * 94 + b"\n" for i in range(20000))
    conn.send(blob)
    conn.close()
    code = cli.wait(timeout=8)
    out = raw_stdout(cli)
    if out != blob:
        raise Fail(WA, f"stdout có {len(out)} byte, mong đợi {len(blob)}")
    if code != 0:
        raise Fail(WA, f"client phải thoát mã 0, nhận {code}")


@group("stress")
@timeout(12)
def test_many_turns(ctx):
    """200 lượt hỏi-đáp xen kẽ"""
    cli, conn = start(ctx)
    expect = ""
    for i in range(200):
        cli.write(f"q{i}\n")
        conn.expect_line(f"q{i}", timeout=0.7)
        conn.send(f"a{i}\n")
        expect += f"a{i}\n"
        cli.expect_stdout(f"a{i}\n", timeout=0.7)
    if cli.stdout() != expect:
        raise Fail(WA, "stdout không khớp toàn bộ chuỗi trả lời")


@group("stress")
@timeout(12)
def test_large_stdin_to_server(ctx):
    """stdin đổ 2 MB lên server (server đọc đều): không mất byte; sau đó stdin EOF thì client đóng kết nối"""
    cli, conn = start(ctx)
    blob = b"".join(b"%06d" % i + b"k" * 94 + b"\n" for i in range(20000))
    step = 65536
    for i in range(0, len(blob), step):
        cli.write(blob[i:i + step])
        conn.expect_bytes(blob[i:i + step], timeout=3.0)
    cli.close_stdin()
    conn.expect_closed(timeout=1.5)
    if cli.wait(timeout=1.5) != 0:
        raise Fail(WA, "client phải thoát mã 0")
