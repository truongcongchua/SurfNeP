// Lời giải mẫu: server lặp như tcp_server.c; mỗi client có bộ đệm riêng (biến cục bộ), tách từng dòng.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>

#define BUF_SIZE 4096

void serve(int client) {
    char buf[BUF_SIZE];  // dữ liệu đã nhận nhưng chưa xử lý; mỗi lần serve có bản riêng
    int buflen = 0;
    int k = 0;           // số thứ tự dòng trong kết nối này
    for (;;) {
        int n = recv(client, buf + buflen, BUF_SIZE - buflen, 0);
        if (n <= 0) return;  // client đóng/lỗi: bỏ dòng dở dang
        buflen += n;

        // Xử lý mọi dòng hoàn chỉnh đang có trong bộ đệm
        int start = 0;
        for (;;) {
            char *nl = memchr(buf + start, '\n', buflen - start);
            if (!nl) break;
            int len = (int)(nl - (buf + start));
            char line[BUF_SIZE];
            memcpy(line, buf + start, len);
            if (len > 0 && line[len - 1] == '\r') len--;
            start = (int)(nl - buf) + 1;

            if (len == 4 && memcmp(line, "QUIT", 4) == 0) {
                send(client, "BYE\n", 4, 0);
                return;
            }
            k++;
            char reply[BUF_SIZE + 32];
            int r = sprintf(reply, "%d ", k);
            for (int i = 0; i < len; i++)
                reply[r++] = (line[i] >= 'a' && line[i] <= 'z') ? line[i] - 'a' + 'A' : line[i];
            reply[r++] = '\n';
            send(client, reply, r, 0);
        }
        // Giữ phần dư (dòng chưa đủ) ở đầu bộ đệm
        memmove(buf, buf + start, buflen - start);
        buflen -= start;
    }
}

int main(int argc, char *argv[]) {
    if (argc != 2) {
        printf("Usage: %s <port>\n", argv[0]);
        return 1;
    }
    int listener = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    int opt = 1;
    setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));
    struct sockaddr_in addr;
    addr.sin_family = AF_INET;
    addr.sin_port = htons(atoi(argv[1]));
    addr.sin_addr.s_addr = INADDR_ANY;
    if (bind(listener, (struct sockaddr *)&addr, sizeof(addr)) == -1) {
        perror("bind() failed");
        return 1;
    }
    if (listen(listener, 5) == -1) {
        perror("listen() failed");
        return 1;
    }
    for (;;) {
        int client = accept(listener, NULL, NULL);
        if (client == -1) continue;
        serve(client);
        close(client);
    }
}
