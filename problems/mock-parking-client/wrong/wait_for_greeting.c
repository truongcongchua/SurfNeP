// Sai có chủ đích: theo thói quen các đề trước, đọc "lời chào" ngay sau connect. Server bãi xe không chào
// nên client đứng chờ mãi (hoặc nuốt mất phản hồi đầu tiên).
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>

static char buf[8192];
static int buflen = 0;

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
        int k = recv(sock, buf + buflen, sizeof(buf) - buflen, 0);
        if (k <= 0) return 0;
        buflen += k;
    }
}

int main(int argc, char *argv[]) {
    if (argc != 3) return 1;
    int s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    struct sockaddr_in a;
    a.sin_family = AF_INET;
    a.sin_port = htons(atoi(argv[2]));
    a.sin_addr.s_addr = inet_addr(argv[1]);
    if (connect(s, (struct sockaddr *)&a, sizeof a) == -1) return 1;
    char line[8192], in[8192];
    if (!read_line(s, line)) return 0;  // chờ lời chào: không bao giờ tới
    puts(line);
    fflush(stdout);
    while (fgets(in, sizeof in, stdin)) {
        send(s, in, strlen(in), 0);
        if (!read_line(s, line)) break;
        puts(line);
        fflush(stdout);
        if (!strcmp(in, "QUIT\n")) break;
    }
    close(s);
    return 0;
}
