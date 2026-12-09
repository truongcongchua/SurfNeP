// SAI có chủ đích (một lỗi): đọc 'lời chào' ngay sau connect: server bãi xe không chào nên client đứng chờ
// Lời giải mẫu: connect, rồi lặp: đọc một dòng từ bàn phím -> gửi nguyên văn -> đọc ĐÚNG MỘT dòng phản hồi -> in.
// Server không chào nên client nói trước; mọi phản hồi đều chỉ một dòng, kể cả LIST (một dòng dài).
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
    read_line(client_socket, line);
    puts(line);
    while (fgets(input, sizeof(input), stdin)) {
        size_t n = strlen(input);
        if (input[n - 1] != '\n') {  // dòng cuối không có '\n'
            input[n++] = '\n';
            input[n] = 0;
        }
        send(client_socket, input, n, 0);
        int is_quit = strcmp(input, "QUIT\n") == 0;

        if (!read_line(client_socket, line)) break;  // server đóng
        puts(line);
        fflush(stdout);
        if (is_quit) break;  // QUIT xong: không chờ thêm lệnh
    }
    close(client_socket);
    return 0;
}
