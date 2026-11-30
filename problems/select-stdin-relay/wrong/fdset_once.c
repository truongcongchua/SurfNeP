// SAI có chủ đích: dựng fd_set một lần trước vòng lặp; select xoá fd chưa sẵn sàng nên các vòng sau chỉ còn một fd.
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <sys/select.h>

int main(int argc, char *argv[]) {
    int s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    struct sockaddr_in a;
    a.sin_family = AF_INET;
    a.sin_port = htons(atoi(argv[2]));
    a.sin_addr.s_addr = inet_addr(argv[1]);
    if (connect(s, (struct sockaddr *)&a, sizeof(a)) == -1) { perror("connect"); return 1; }
    fd_set fds;
    FD_ZERO(&fds);
    FD_SET(s, &fds);
    FD_SET(STDIN_FILENO, &fds);
    char buf[4096];
    while (1) {
        if (select(s + 1, &fds, NULL, NULL, NULL) < 0) break;
        if (FD_ISSET(s, &fds)) {
            int m = recv(s, buf, sizeof(buf), 0);
            if (m <= 0) break;
            fwrite(buf, 1, m, stdout);
            fflush(stdout);
        }
        if (FD_ISSET(STDIN_FILENO, &fds)) {
            int n = read(STDIN_FILENO, buf, sizeof(buf));
            if (n <= 0) break;
            send(s, buf, n, 0);
        }
    }
    close(s);
    return 0;
}
