// Lời giải mẫu: mỗi dòng bàn phím là một datagram; chờ phản hồi 1 giây bằng select, không có thì gửi lại,
// tối đa 3 lần gửi; hết 3 lần thì in TIMEOUT.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <sys/select.h>

#define TRIES 3

// Chờ datagram tối đa 1 giây. Trả về số byte nhận được, -1 nếu hết giờ.
static int wait_reply(int sock, char *buf, int cap) {
    fd_set read_fds;
    FD_ZERO(&read_fds);
    FD_SET(sock, &read_fds);
    struct timeval timeout;  // select có thể sửa timeout nên đặt lại mỗi lần
    timeout.tv_sec = 1;
    timeout.tv_usec = 0;
    if (select(sock + 1, &read_fds, NULL, NULL, &timeout) <= 0) return -1;
    return recvfrom(sock, buf, cap, 0, NULL, NULL);
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <server_ip> <port>\n", argv[0]);
        return 1;
    }
    struct sockaddr_in addr;
    addr.sin_family = AF_INET;
    addr.sin_port = htons(atoi(argv[2]));
    addr.sin_addr.s_addr = inet_addr(argv[1]);
    if (addr.sin_addr.s_addr == INADDR_NONE) {
        fprintf(stderr, "dia chi IP khong hop le: %s\n", argv[1]);
        return 1;
    }
    int sock = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);

    char line[4096], reply[8192];
    while (fgets(line, sizeof(line), stdin) != NULL) {
        size_t n = strlen(line);
        if (n && line[n - 1] == '\n') line[--n] = 0;
        if (n && line[n - 1] == '\r') line[--n] = 0;
        if (n == 0) continue;  // dòng trống: không gửi, không in

        int k = -1;
        for (int t = 0; t < TRIES && k < 0; t++) {
            sendto(sock, line, n, 0, (struct sockaddr *)&addr, sizeof(addr));
            k = wait_reply(sock, reply, sizeof(reply));
        }
        if (k < 0) {
            printf("TIMEOUT\n");
        } else {
            fwrite(reply, 1, k, stdout);
            if (k == 0 || reply[k - 1] != '\n') printf("\n");
        }
        fflush(stdout);
        if (strcmp(line, "QUIT") == 0) break;
    }
    close(sock);
    return 0;
}
