// Lời giải mẫu: connect, rồi lặp: đọc một dòng từ bàn phím.
//  - Dòng đúng dạng "WAIT ORDxxxx n" (n = 1..60): KHÔNG gửi dòng này; gửi "STATUS ORDxxxx", đọc một dòng phản hồi; còn PENDING và
//    chưa quá n lần hỏi thêm thì ngủ 1 giây rồi hỏi lại; cuối cùng in đúng MỘT dòng (phản hồi cuối).
//  - Dòng khác: gửi nguyên văn, đọc ĐÚNG MỘT dòng phản hồi, in.
// Server không chào nên client nói trước; mọi phản hồi đều chỉ một dòng.
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>

static char buf[8192];  // dữ liệu đã nhận nhưng chưa tách thành dòng
static int buflen = 0;

// Đọc một dòng (không gồm '\n') vào line. Trả về 0 nếu server đóng/lỗi trước khi có đủ một dòng.
static int read_line(int sock, char *line) {
    for (;;) {
        char *nl = memchr(buf, '\n', buflen);
        if (nl) {
            int n = (int)(nl - buf);
            memcpy(line, buf, n);
            line[n] = 0;
            memmove(buf, nl + 1, buflen - (n + 1));
            buflen -= n + 1;
            return 1;
        }
        if (buflen == sizeof(buf)) return 0;
        int k = recv(sock, buf + buflen, sizeof(buf) - buflen, 0);
        if (k <= 0) return 0;
        buflen += k;
    }
}

// "WAIT ORDxxxx n": đúng một dấu cách giữa các thành phần, mã = ORD + 4 chữ số, n = 1..60 không có số 0 đứng đầu.
static int parse_wait(const char *line, char *code, int *n) {
    if (strlen(line) < 14 || strncmp(line, "WAIT ORD", 8) != 0) return 0;
    for (int i = 8; i < 12; i++)
        if (line[i] < '0' || line[i] > '9') return 0;
    if (line[12] != ' ') return 0;
    const char *p = line + 13;
    if (p[0] < '1' || p[0] > '9') return 0;
    int v = p[0] - '0';
    if (p[1] != 0) {
        if (p[1] < '0' || p[1] > '9' || p[2] != 0) return 0;
        v = v * 10 + (p[1] - '0');
    }
    if (v < 1 || v > 60) return 0;
    memcpy(code, line + 5, 7);
    code[7] = 0;
    *n = v;
    return 1;
}

// Phản hồi còn "đang chờ": bắt đầu bằng "200 OK " và thành phần thứ 4 là PENDING.
static int is_pending(const char *resp) {
    char tmp[8192];
    snprintf(tmp, sizeof tmp, "%s", resp);
    char *save = NULL;
    char *t[4] = { 0 };
    int k = 0;
    for (char *s = strtok_r(tmp, " ", &save); s && k < 4; s = strtok_r(NULL, " ", &save)) t[k++] = s;
    return k == 4 && !strcmp(t[0], "200") && !strcmp(t[1], "OK") && !strcmp(t[3], "PENDING");
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <server_ip> <port>\n", argv[0]);
        return 1;
    }
    signal(SIGPIPE, SIG_IGN);  // gửi vào kết nối đã đóng: không để cả chương trình chết
    int client_socket = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    struct sockaddr_in server_addr;
    server_addr.sin_family = AF_INET;
    server_addr.sin_port = htons(atoi(argv[2]));
    server_addr.sin_addr.s_addr = inet_addr(argv[1]);
    if (connect(client_socket, (struct sockaddr *)&server_addr, sizeof(server_addr)) == -1) {
        perror("connect");
        close(client_socket);
        exit(EXIT_FAILURE);
    }

    char line[8192], input[8192];
    while (fgets(input, sizeof(input), stdin)) {
        size_t n = strlen(input);
        if (input[n - 1] != '\n') {  // dòng cuối không có '\n'
            input[n++] = '\n';
            input[n] = 0;
        }
        input[n - 1] = 0;  // tạm bỏ '\n' để phân tích
        char code[8];
        int wait_n;
        if (parse_wait(input, code, &wait_n)) {
            char query[32];
            snprintf(query, sizeof query, "STATUS %s\n", code);
            int polls = 0, ok = 1;
            for (;;) {
                send(client_socket, query, strlen(query), 0);
                if (!read_line(client_socket, line)) {
                    ok = 0;
                    break;
                }
                if (!is_pending(line) || polls >= wait_n) break;
                polls++;
                sleep(1);
            }
            if (!ok) break;  // server đóng giữa lúc chờ
            puts(line);
            fflush(stdout);
            continue;
        }
        int is_quit = strcmp(input, "QUIT") == 0;
        input[n - 1] = '\n';
        send(client_socket, input, n, 0);

        if (!read_line(client_socket, line)) break;  // server đóng
        puts(line);
        fflush(stdout);
        if (is_quit) break;  // QUIT xong: không chờ thêm lệnh
    }
    close(client_socket);
    return 0;
}
