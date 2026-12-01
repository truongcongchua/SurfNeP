"""Test dùng chung cho client của các đề thi thử "đúng format": bộ chấm đóng vai server (lời chào 200 OK / 503,
phản hồi một dòng, riêng vài lệnh có phản hồi nhiều dòng). Client đọc bàn phím (stdin), gửi nguyên văn từng dòng,
đọc đủ phản hồi rồi in ra stdout.

framing = "end":   khối = "200 OK" + các dòng dữ liệu + "END"
framing = "count": khối = "200 OK <k>" + đúng k dòng dữ liệu
"""
import socket
import time

from njlib import WA, Fail, group, sample, timeout


def text(lines):
    return "".join(x + "\n" for x in lines)


def start(ctx, greet="200 OK"):
    srv = ctx.mock_server()
    cli = ctx.run_client("127.0.0.1", srv.port)
    conn = srv.accept()
    if greet is not None:
        conn.send(greet + "\n")
    return cli, conn


def got(conn, cmd, timeout=1.5):
    """Server nhận đúng nguyên văn cmd + '\\n'."""
    conn.expect_bytes((cmd + "\n").encode(), timeout=timeout)


def exchange(cli, conn, cmd, reply_lines, shown):
    cli.write(cmd + "\n")
    got(conn, cmd)
    conn.send(text(reply_lines))
    shown.extend(reply_lines)
    cli.expect_stdout(text(shown), timeout=2.0)


def check_final(cli, shown, code=0, timeout=2.0):
    c = cli.wait(timeout=timeout)
    if c != code:
        raise Fail(WA, f"client phải thoát mã {code}, nhận được {c}")
    out = cli.stdout()
    if out != text(shown):
        raise Fail(WA, f"stdout mong đợi {text(shown)!r:.400}, nhận được {out!r:.400}")


def exam_client_suite(framing, session, block_cmds, block_data, block_err, singles, not_block, Model, pool,
                      lookalikes, not_block_reply="200 OK"):
    """session: [(lệnh, [dòng phản hồi])] của ví dụ trong đề (kết thúc bằng QUIT).
    block_cmds: các dòng gõ vào có phản hồi nhiều dòng; block_data: vài dòng dữ liệu mẫu cho khối;
    block_err: phản hồi lỗi một dòng của lệnh khối; singles: [(lệnh, phản hồi một dòng)] (có cả dòng 200 OK ...);
    not_block: các dòng gõ vào KHÔNG phải lệnh khối dù trông giống; Model/pool: mô hình và tập lệnh cho phiên ngẫu nhiên;
    lookalikes: các dòng dữ liệu dễ gây nhầm (END..., 200 OK 3...)."""
    T = {}

    def add(fn):
        T[fn.__name__] = fn
        return fn

    def block(data):
        if framing == "end":
            return ["200 OK"] + list(data) + ["END"]
        return [f"200 OK {len(data)}"] + list(data)

    B = block_cmds[0]

    @add
    @sample
    def test_example(ctx):
        """Ví dụ trong đề: lời chào rồi một phiên đầy đủ, kết thúc bằng QUIT"""
        cli, conn = start(ctx)
        shown = ["200 OK"]
        cli.expect_stdout("200 OK\n")
        for cmd, rep in session:
            exchange(cli, conn, cmd, rep, shown)
        conn.close()
        check_final(cli, shown)

    @add
    @sample
    def test_wait_for_whole_response(ctx):
        """stdin có sẵn nhiều lệnh: lệnh sau chỉ được gửi sau khi nhận hết phản hồi nhiều dòng của lệnh trước"""
        cli, conn = start(ctx)
        s_cmd, s_rep = singles[0]
        cli.write(f"{B}\n{s_cmd}\n")
        got(conn, B)
        rep = block(block_data)
        conn.send(text(rep[:-1]))
        conn.expect_silence(0.4)  # khối chưa đủ: không được gửi lệnh sau
        conn.send(text(rep[-1:]))
        got(conn, s_cmd)
        conn.send(s_rep + "\n")
        cli.close_stdin()
        check_final(cli, ["200 OK"] + rep + [s_rep])

    @add
    @group("basic")
    def test_greeting_printed_without_input(ctx):
        """Lời chào hiện ra ngay khi người dùng chưa gõ gì, và client chưa gửi gì"""
        cli, conn = start(ctx)
        cli.expect_stdout("200 OK\n", timeout=1.0)
        conn.expect_silence(0.3)
        cli.close_stdin()
        check_final(cli, ["200 OK"])

    @add
    @group("basic")
    def test_busy_greeting(ctx):
        """Lời chào 503 SERVER_BUSY: in ra, thoát mã 0, không đợi bàn phím"""
        cli, conn = start(ctx, greet="503 SERVER_BUSY")
        conn.close()
        check_final(cli, ["503 SERVER_BUSY"])

    @add
    @group("basic")
    def test_commands_sent_verbatim(ctx):
        """Mỗi dòng gõ vào được gửi nguyên văn + \\n (kể cả lệnh sai, dòng trống); phản hồi in đủ"""
        cli, conn = start(ctx)
        shown = ["200 OK"]
        for cmd in ["HELLO", "", B.lower(), "  " + B, B + "  x  y"]:
            exchange(cli, conn, cmd, ["400 BAD_REQUEST"], shown)
        cli.close_stdin()
        check_final(cli, shown)

    @add
    @group("basic")
    def test_single_line_responses_do_not_wait(ctx):
        """Lệnh thường có phản hồi một dòng (kể cả bắt đầu bằng 200): không được chờ thêm"""
        cli, conn = start(ctx)
        cli.write("".join(c + "\n" for c, _ in singles))
        shown = ["200 OK"]
        for cmd, rep in singles:
            got(conn, cmd, timeout=0.8)
            conn.send(rep + "\n")
            shown.append(rep)
        cli.close_stdin()
        check_final(cli, shown)

    @add
    @group("basic")
    def test_block_error_is_single_line(ctx):
        """Lệnh nhiều dòng bị lỗi: phản hồi chỉ một dòng, lệnh sau được gửi ngay"""
        cli, conn = start(ctx)
        shown = ["200 OK"]
        cli.write("".join(f"{b}\n" for b in block_cmds) + "QUIT\n")
        for b in block_cmds:
            got(conn, b, timeout=0.8)
            conn.send(block_err + "\n")
            shown.append(block_err)
        got(conn, "QUIT", timeout=0.8)
        conn.send("200 OK\n")
        shown.append("200 OK")
        check_final(cli, shown)

    @add
    @group("basic")
    def test_every_block_command(ctx):
        """Mọi lệnh có phản hồi nhiều dòng đều được đọc đủ"""
        cli, conn = start(ctx)
        shown = ["200 OK"]
        for b in block_cmds:
            exchange(cli, conn, b, block(block_data), shown)
            exchange(cli, conn, singles[0][0], [singles[0][1]], shown)
        cli.close_stdin()
        check_final(cli, shown)

    @add
    @group("basic")
    def test_only_real_block_commands(ctx):
        """Dòng gõ vào không phải lệnh nhiều dòng (dù giống, và dù server trả 200): chỉ đọc một dòng"""
        cli, conn = start(ctx)
        cli.write("".join(x + "\n" for x in not_block) + f"{B}\n{singles[0][0]}\n")
        shown = ["200 OK"]
        for x in not_block:
            got(conn, x, timeout=0.8)
            conn.send(not_block_reply + "\n")
            shown.append(not_block_reply)
        got(conn, B, timeout=0.8)
        rep = block(block_data)
        conn.send(text(rep))
        shown += rep
        got(conn, singles[0][0], timeout=0.8)
        conn.send(singles[0][1] + "\n")
        shown.append(singles[0][1])
        cli.close_stdin()
        check_final(cli, shown)

    @add
    @group("basic")
    def test_quit_exits_even_if_stdin_open(ctx):
        """Sau phản hồi của QUIT, client thoát mã 0 dù stdin còn mở và còn dòng chưa đọc"""
        cli, conn = start(ctx)
        cli.write(f"QUIT\n{B}\n")
        got(conn, "QUIT")
        conn.send("200 OK\n")
        conn.close()
        check_final(cli, ["200 OK", "200 OK"], timeout=1.5)

    @add
    @group("basic")
    def test_stdin_eof_closes_connection(ctx):
        """stdin hết dữ liệu: client đóng kết nối (server thấy EOF) và thoát mã 0"""
        cli, conn = start(ctx)
        shown = ["200 OK"]
        exchange(cli, conn, singles[0][0], [singles[0][1]], shown)
        cli.close_stdin()
        conn.expect_closed(timeout=1.5)
        check_final(cli, shown)

    @add
    @group("edge")
    def test_last_line_without_newline(ctx):
        """Dòng cuối của stdin không có \\n: vẫn gửi kèm \\n và in phản hồi"""
        cli, conn = start(ctx)
        cli.write(f"{singles[0][0]}\n{B}")
        cli.close_stdin()
        got(conn, singles[0][0])
        conn.send(singles[0][1] + "\n")
        got(conn, B, timeout=1.0)
        rep = block(block_data)
        conn.send(text(rep))
        check_final(cli, ["200 OK", singles[0][1]] + rep)

    @add
    @group("edge")
    def test_empty_block(ctx):
        """Phản hồi nhiều dòng nhưng không có dòng dữ liệu nào"""
        cli, conn = start(ctx)
        shown = ["200 OK"]
        exchange(cli, conn, B, block([]), shown)
        exchange(cli, conn, singles[0][0], [singles[0][1]], shown)
        cli.close_stdin()
        check_final(cli, shown)

    @add
    @group("edge")
    def test_lookalike_data_lines(ctx):
        """Dòng dữ liệu giống dòng kết thúc / dòng trạng thái không làm client đọc sai"""
        cli, conn = start(ctx)
        shown = ["200 OK"]
        exchange(cli, conn, B, block(lookalikes), shown)
        exchange(cli, conn, singles[0][0], [singles[0][1]], shown)
        cli.close_stdin()
        check_final(cli, shown)

    @add
    @group("edge")
    def test_long_lines(ctx):
        """Dòng phản hồi dài 1000 byte"""
        cli, conn = start(ctx)
        shown = ["200 OK"]
        exchange(cli, conn, B, block(["A" * 999, "B" * 1000]), shown)
        exchange(cli, conn, singles[0][0], ["409 " + "x" * 996], shown)
        cli.close_stdin()
        check_final(cli, shown)

    @add
    @group("edge")
    def test_many_exchanges(ctx):
        """Nhiều phản hồi liên tiếp, mỗi phản hồi in ra trước khi lệnh sau được gõ"""
        cli, conn = start(ctx)
        shown = ["200 OK"]
        for i in range(6):
            exchange(cli, conn, B, block(block_data[: i % (len(block_data) + 1)]), shown)
            cmd, rep = singles[i % len(singles)]
            exchange(cli, conn, cmd, [rep], shown)
        cli.close_stdin()
        check_final(cli, shown)

    @add
    @group("edge")
    def test_connection_refused(ctx):
        """Server không mở cổng: báo lỗi, thoát mã khác 0"""
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        cli = ctx.run_client("127.0.0.1", port)
        code = cli.wait(timeout=3)
        if code <= 0:
            raise Fail(WA, f"không kết nối được mà client thoát mã {code}: phải thoát mã dương khác 0")

    @add
    @group("stream")
    def test_greeting_split(ctx):
        """Lời chào đến từng byte"""
        cli, conn = start(ctx, greet=None)
        conn.send_slowly("200 OK\n", chunk=1, delay=0.05)
        cli.expect_stdout("200 OK\n", timeout=1.5)
        shown = ["200 OK"]
        exchange(cli, conn, singles[0][0], [singles[0][1]], shown)
        cli.close_stdin()
        check_final(cli, shown)

    @add
    @group("stream")
    def test_responses_byte_by_byte(ctx):
        """Mọi phản hồi (kể cả nhiều dòng) đến từng byte một"""
        cli, conn = start(ctx)
        shown = ["200 OK"]
        for cmd, rep in [(singles[0][0], [singles[0][1]]), (B, block(block_data)), (singles[-1][0], [singles[-1][1]])]:
            cli.write(cmd + "\n")
            got(conn, cmd)
            conn.send_slowly(text(rep), chunk=1, delay=0.002)
            shown += rep
            cli.expect_stdout(text(shown), timeout=2.0)
        cli.close_stdin()
        check_final(cli, shown)

    @add
    @group("stream")
    def test_block_split_at_worst_places(ctx):
        """Khối bị cắt ngay giữa dòng đầu và giữa dòng cuối; có những khoảng nghỉ"""
        cli, conn = start(ctx)
        cli.write(f"{B}\n{singles[0][0]}\n")
        got(conn, B)
        rep = text(block(block_data))
        cuts = [5, len(rep) - 3, len(rep) - 1]
        prev = 0
        for k in cuts:
            conn.send(rep[prev:k])
            prev = k
            time.sleep(0.1)
            conn.expect_silence(0.05)
        conn.send(rep[prev:])
        got(conn, singles[0][0], timeout=1.0)
        conn.send(singles[0][1] + "\n")
        cli.close_stdin()
        check_final(cli, ["200 OK"] + block(block_data) + [singles[0][1]])

    @add
    @group("stream")
    def test_block_and_greeting_glued(ctx):
        """Cả khối nhiều dòng (dài) đến trong một lần gửi"""
        cli, conn = start(ctx)
        shown = ["200 OK"]
        exchange(cli, conn, B, block(block_data * 5), shown)
        cli.close_stdin()
        check_final(cli, shown)

    @add
    @group("stream")
    @timeout(12)
    def test_random_chunks_session(ctx):
        """Phiên 40 lệnh, phản hồi (theo mô hình server) cắt mảnh ngẫu nhiên 1–9 byte"""
        rng = ctx.rng
        m, st = Model(), {}
        cli, conn = start(ctx)
        shown = ["200 OK"]
        for _ in range(40):
            cmd = rng.choice(pool)
            cli.write(cmd + "\n")
            got(conn, cmd)
            rep, _ = m.run(st, cmd)
            conn.send_chunks(text(rep), rng, 1, 9, delay=0)
            shown += rep
            cli.expect_stdout(text(shown), timeout=2.0)
        cli.close_stdin()
        check_final(cli, shown)

    @add
    @group("robust")
    def test_server_closes_after_command(ctx):
        """Server đóng sau khi nhận lệnh, không trả lời: client thoát mã 0, không treo ở fgets"""
        cli, conn = start(ctx)
        cli.write(singles[0][0] + "\n")
        got(conn, singles[0][0])
        conn.close()
        check_final(cli, ["200 OK"], timeout=1.5)

    @add
    @group("robust")
    def test_server_closes_mid_block(ctx):
        """Server đóng giữa phản hồi nhiều dòng: in những dòng đầy đủ đã nhận, thoát mã 0"""
        cli, conn = start(ctx)
        cli.write(B + "\n")
        got(conn, B)
        rep = block(block_data)
        conn.send(text(rep[:2]) + "dang do")
        time.sleep(0.1)
        conn.close()
        check_final(cli, ["200 OK"] + rep[:2], timeout=1.5)

    @add
    @group("robust")
    def test_server_reset(ctx):
        """Server reset khi client đang chờ phản hồi: thoát mã 0, không treo"""
        cli, conn = start(ctx)
        cli.write(B + "\n")
        got(conn, B)
        time.sleep(0.05)
        conn.reset()
        check_final(cli, ["200 OK"], timeout=1.5)

    @add
    @group("robust")
    def test_server_closes_while_idle(ctx):
        """Server đóng khi người dùng chưa gõ gì; lệnh gõ sau đó không làm client treo; thoát mã 0"""
        cli, conn = start(ctx)
        cli.expect_stdout("200 OK\n")
        conn.close()
        time.sleep(0.2)
        cli.write(singles[0][0] + "\n")
        check_final(cli, ["200 OK"], timeout=2.0)

    @add
    @group("stress")
    @timeout(20)
    def test_many_commands_and_big_block(ctx):
        """300 lệnh liên tiếp, trong đó có khối 2000 dòng"""
        cli, conn = start(ctx)
        shown = ["200 OK"]
        big = block([f"row{i:05d}|" + "x" * (i % 40) for i in range(2000)])
        cmds = [B if i % 100 == 50 else singles[i % len(singles)][0] for i in range(300)]
        cli.write("".join(c + "\n" for c in cmds))
        for i, c in enumerate(cmds):
            got(conn, c, timeout=3.0)
            rep = big if c == B else [singles[i % len(singles)][1]]
            conn.send(text(rep))
            shown += rep
        cli.close_stdin()
        check_final(cli, shown, timeout=5.0)

    return T
