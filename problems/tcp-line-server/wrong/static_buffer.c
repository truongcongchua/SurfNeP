// SAI có chủ đích: bộ đệm và bộ đếm toàn cục, không làm sạch khi sang client mới (dữ liệu dở của client trước lọt sang).
#include <arpa/inet.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

static char buf[8192];
static int buflen = 0, k = 0;

int main(int argc, char *argv[]) {
    (void)argc;
    int ls = socket(AF_INET, SOCK_STREAM, 0);
    int yes = 1;
    setsockopt(ls, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes);
    struct sockaddr_in a = {0};
    a.sin_family = AF_INET;
    a.sin_port = htons(atoi(argv[1]));
    bind(ls, (struct sockaddr *)&a, sizeof a);
    listen(ls, 5);
    for (;;) {
        int c = accept(ls, NULL, NULL);
        int done = 0;
        while (!done) {
            int n = recv(c, buf + buflen, sizeof buf - buflen, 0);
            if (n <= 0) break;
            buflen += n;
            char *nl;
            while (!done && (nl = memchr(buf, '\n', buflen))) {
                int len = nl - buf;
                char line[8192];
                memcpy(line, buf, len);
                if (len && line[len - 1] == '\r') len--;
                int off = (int)(nl - buf) + 1;
                memmove(buf, buf + off, buflen - off);
                buflen -= off;
                if (len == 4 && !memcmp(line, "QUIT", 4)) {
                    send(c, "BYE\n", 4, 0);
                    done = 1;
                    break;
                }
                char out[8300];
                int r = sprintf(out, "%d ", ++k);
                for (int i = 0; i < len; i++) out[r++] = (line[i] >= 'a' && line[i] <= 'z') ? line[i] - 32 : line[i];
                out[r++] = '\n';
                send(c, out, r, 0);
            }
        }
        close(c);
    }
}
