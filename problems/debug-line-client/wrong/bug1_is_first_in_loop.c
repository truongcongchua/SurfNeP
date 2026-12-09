// SAI có chủ đích (một lỗi): is_first khai báo trong vòng recv nên đặt lại true sau mỗi lần nhận
// Bản đúng: gửi LIST, đọc từng dòng (giữ phần dư giữa các lần recv), in tới dòng END.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>

#define MAX_BUFFER 4096

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <ip> <port>\n", argv[0]);
        return 1;
    }
    int client_socket = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (client_socket == -1) {
        perror("socket");
        exit(EXIT_FAILURE);
    }

    struct sockaddr_in addr;
    addr.sin_family = AF_INET;
    addr.sin_port = htons(atoi(argv[2]));
    addr.sin_addr.s_addr = inet_addr(argv[1]);
    if (connect(client_socket, (struct sockaddr*)&addr, sizeof(addr)) == -1) {
        perror("connect");
        close(client_socket);
        exit(EXIT_FAILURE);
    }

    send(client_socket, "LIST\n", 5, 0);

    char buffer[MAX_BUFFER];
    int buffered_len = 0;
    bool stop = false;
    while (!stop) {
        int bytes_recv = recv(client_socket, buffer + buffered_len, sizeof(buffer) - buffered_len - 1, 0);
        if (bytes_recv <= 0) break;
        buffered_len += bytes_recv;
        buffer[buffered_len] = '\0';

        char *line_start = buffer;
        char *line_end;
        bool is_first = true;
        while ((line_end = strchr(line_start, '\n')) != NULL) {
            *line_end = '\0';
            printf("%s\n", line_start);
            if (is_first) {
                is_first = false;
                if (strncmp(line_start, "200", 3) != 0) stop = true;
            } else if (strcmp(line_start, "END") == 0) {
                stop = true;
            }
            line_start = line_end + 1;
            if (stop) break;
        }

        buffered_len -= (line_start - buffer);
        memmove(buffer, line_start, buffered_len);
        if (buffered_len >= (int)sizeof(buffer) - 1) buffered_len = 0;
    }

    close(client_socket);
    return 0;
}
