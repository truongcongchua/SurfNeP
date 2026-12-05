// SAI có chủ đích: giả định một recv() chứa trọn dòng lệnh và toàn bộ khối dữ liệu của PUT.
#include <arpa/inet.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

static char names[100][40];
static char *data[100];
static int lens[100];
static int cnt = 0;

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
        static char buf[70000];
        int n;
        while ((n = recv(c, buf, sizeof buf - 1, 0)) > 0) {
            buf[n] = 0;
            char nm[64];
            int len;
            if (sscanf(buf, "PUT %63s %d", nm, &len) == 2) {
                char *body = strchr(buf, '\n') + 1;
                int i;
                for (i = 0; i < cnt; i++)
                    if (!strcmp(names[i], nm)) break;
                if (i == cnt) strcpy(names[cnt++], nm);
                data[i] = malloc(len + 1);
                memcpy(data[i], body, len);
                lens[i] = len;
                send(c, "200 OK\n", 7, 0);
            } else if (sscanf(buf, "GET %63s", nm) == 1) {
                int i;
                for (i = 0; i < cnt; i++)
                    if (!strcmp(names[i], nm)) break;
                if (i == cnt) {
                    send(c, "404 NOT_FOUND\n", 14, 0);
                } else {
                    char h[32];
                    int hl = sprintf(h, "200 %d\n", lens[i]);
                    send(c, h, hl, 0);
                    send(c, data[i], lens[i], 0);
                }
            } else if (!strncmp(buf, "QUIT", 4)) {
                send(c, "200 BYE\n", 8, 0);
                break;
            } else {
                send(c, "400 BAD_REQUEST\n", 16, 0);
            }
        }
        close(c);
    }
}
