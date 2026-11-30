// SAI có chủ đích: chờ lần lượt (đọc stdin rồi mới recv) thay vì select -> phía im lặng làm phía kia đơ.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>

int main(int argc, char *argv[]) {
    int s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    struct sockaddr_in a;
    a.sin_family = AF_INET;
    a.sin_port = htons(atoi(argv[2]));
    a.sin_addr.s_addr = inet_addr(argv[1]);
    if (connect(s, (struct sockaddr *)&a, sizeof(a)) == -1) { perror("connect"); return 1; }
    char buf[4096];
    while (1) {
        int n = read(STDIN_FILENO, buf, sizeof(buf));
        if (n <= 0) break;
        send(s, buf, n, 0);
        int m = recv(s, buf, sizeof(buf), 0);
        if (m <= 0) break;
        fwrite(buf, 1, m, stdout);
        fflush(stdout);
    }
    close(s);
    return 0;
}
