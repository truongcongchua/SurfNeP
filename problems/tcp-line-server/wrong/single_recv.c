// SAI có chủ đích: giả định một recv() là đúng một dòng (bỏ sót dòng dính nhau, vỡ khi dòng bị cắt).
#include <arpa/inet.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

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
        char buf[2048];
        int k = 0, n;
        while ((n = recv(c, buf, sizeof buf - 1, 0)) > 0) {
            while (n > 0 && (buf[n - 1] == '\n' || buf[n - 1] == '\r')) n--;
            buf[n] = 0;
            if (strcmp(buf, "QUIT") == 0) {
                send(c, "BYE\n", 4, 0);
                break;
            }
            for (int i = 0; i < n; i++)
                if (buf[i] >= 'a' && buf[i] <= 'z') buf[i] -= 32;
            char out[2100];
            int r = sprintf(out, "%d %s\n", ++k, buf);
            send(c, out, r, 0);
        }
        close(c);
    }
}
