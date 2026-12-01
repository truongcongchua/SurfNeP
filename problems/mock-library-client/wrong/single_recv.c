// Sai có chủ đích: mỗi lệnh gửi xong chỉ recv MỘT lần và in nguyên bộ đệm
// (đúng trên mạng nhanh, hỏng khi TCP cắt hay dồn dữ liệu).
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
    char buf[65536], in[8192];
    int n = recv(s, buf, sizeof buf - 1, 0);
    if (n <= 0) return 0;
    buf[n] = 0;
    fputs(buf, stdout);
    fflush(stdout);
    while (fgets(in, sizeof in, stdin)) {
        send(s, in, strlen(in), 0);
        n = recv(s, buf, sizeof buf - 1, 0);
        if (n <= 0) break;
        buf[n] = 0;
        fputs(buf, stdout);
        fflush(stdout);
        if (!strncmp(in, "QUIT", 4)) break;
    }
    close(s);
    return 0;
}
