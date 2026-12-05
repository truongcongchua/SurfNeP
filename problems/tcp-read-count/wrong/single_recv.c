// Sai có chủ đích: coi một lần recv là cả phản hồi (hoạt động trên mạng nhanh, hỏng khi TCP cắt hay dồn dữ liệu).
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>

int main(int argc, char *argv[]) {
    if (argc != 3) return 1;
    int s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    struct sockaddr_in a;
    a.sin_family = AF_INET;
    a.sin_port = htons(atoi(argv[2]));
    a.sin_addr.s_addr = inet_addr(argv[1]);
    if (connect(s, (struct sockaddr *)&a, sizeof a) == -1) return 1;
    send(s, "HISTORY\n", 8, 0);
    char buf[65536];
    int n = recv(s, buf, sizeof buf - 1, 0);
    if (n > 0) {
        buf[n] = 0;
        fputs(buf, stdout);
    }
    close(s);
    return 0;
}
