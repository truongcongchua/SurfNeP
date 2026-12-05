// Lời giải mẫu: connect, gửi "HISTORY\n", đọc dòng đầu; nếu là "200 OK <k>" thì đọc đúng k dòng nữa.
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
        if (buflen == sizeof(buf)) return 0;  // dòng dài bất thường: bỏ cuộc
        int k = recv(sock, buf + buflen, sizeof(buf) - buflen, 0);
        if (k <= 0) return 0;
        buflen += k;
    }
}

// Dòng đầu có dạng "200 OK <k>" (k: 1-4 chữ số)? Có thì trả k, không thì trả -1.
static int parse_count(const char *line) {
    if (strncmp(line, "200 OK ", 7) != 0) return -1;
    const char *p = line + 7;
    int digits = 0, k = 0;
    while (*p >= '0' && *p <= '9') {
        k = k * 10 + (*p - '0');
        digits++;
        p++;
    }
    if (digits < 1 || digits > 4 || *p != 0) return -1;
    return k;
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <ip> <port>\n", argv[0]);
        return 1;
    }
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

    send(client_socket, "HISTORY\n", 8, 0);

    char line[8192];
    if (read_line(client_socket, line)) {
        puts(line);
        int count = parse_count(line);
        for (int i = 0; i < count; i++) {
            if (!read_line(client_socket, line)) break;
            puts(line);
        }
    }
    close(client_socket);
    return 0;
}
