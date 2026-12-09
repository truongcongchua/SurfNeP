// SAI có chủ đích (một lỗi): FD_ZERO/FD_SET một lần trước vòng lặp: select sửa tập, vòng sau chỉ còn fd đã sẵn sàng
// Bản đúng: vòng select theo dõi cả bàn phím và socket; recv/read trả <= 0 thì thoát.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <sys/select.h>

int max(int a, int b) {
    if (a > b) return a;
    else return b;
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <ip> <port>\n", argv[0]);
        return 1;
    }
    int client = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);

    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_port = htons(atoi(argv[2]));
    addr.sin_addr.s_addr = inet_addr(argv[1]);
    if (connect(client, (struct sockaddr*)&addr, sizeof(addr)) == -1) {
        perror("connect");
        close(client);
        exit(EXIT_FAILURE);
    }

    int max_fd = max(STDIN_FILENO, client);
    fd_set read_fds;
    FD_ZERO(&read_fds);
    FD_SET(client, &read_fds);
    FD_SET(STDIN_FILENO, &read_fds);

    while (1) {

        int activity = select(max_fd + 1, &read_fds, NULL, NULL, NULL);

        if (activity < 0) break;
        else {
            if (FD_ISSET(client, &read_fds)) {
                char buffer[1024];
                int bytes_recv = recv(client, buffer, sizeof(buffer), 0);
                if (bytes_recv <= 0) break;
                fwrite(buffer, sizeof(char), bytes_recv, stdout);
                fflush(stdout);
            }
            
            if (FD_ISSET(STDIN_FILENO, &read_fds)) {
                char buffer[1024];
                int bytes_read = read(STDIN_FILENO, buffer, sizeof(buffer));
                if (bytes_read <= 0) break;
                send(client, buffer, bytes_read, 0);
            }
        }
    }

    return 0;
}
