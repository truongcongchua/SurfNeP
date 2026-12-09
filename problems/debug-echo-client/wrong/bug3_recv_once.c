// SAI có chủ đích (một lỗi): recv một lần: echo đến từng mảnh thì in thiếu
// Bản đúng: đọc từng dòng stdin, gửi kèm '\n', đọc đủ một dòng phản hồi rồi in ra.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>

#define MAX_BUFFER 2048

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

    char line[MAX_BUFFER];
    char reply[MAX_BUFFER];
    while (fgets(line, sizeof(line), stdin) != NULL) {
        line[strcspn(line, "\n")] = '\0';   // bỏ '\n' của fgets (nếu có)
        strcat(line, "\n");                 // rồi thêm đúng một '\n' để server nhận đủ một dòng
        send(client_socket, line, strlen(line), 0);

        int bytes_recv = recv(client_socket, reply, sizeof(reply) - 1, 0);
        if (bytes_recv <= 0) {
            close(client_socket);
            return 0;
        }
        reply[bytes_recv] = '\0';
        printf("%s", reply);
    }
    close(client_socket);
    return 0;
}
