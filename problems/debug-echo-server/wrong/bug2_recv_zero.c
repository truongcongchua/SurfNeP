// SAI có chủ đích (một lỗi): recv <= 0 viết thành < 0: client đóng (recv = 0) mà vẫn lặp mãi
// Bản đúng: server echo lặp, mỗi client phục vụ xong thì close.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>

#define MAX_BUFFER 1024

int main(int argc, char *argv[]) {
    if (argc != 2) {
        printf("Usage: %s <port>\n", argv[0]);
        return 1;
    }
    int listener = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (listener == -1) {
        perror("socket");
        exit(EXIT_FAILURE);
    }
    int opt = 1;
    setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));

    struct sockaddr_in addr;
    addr.sin_family = AF_INET;
    addr.sin_port = htons(atoi(argv[1]));
    addr.sin_addr.s_addr = INADDR_ANY;
    if (bind(listener, (struct sockaddr*)&addr, sizeof(addr)) == -1) {
        perror("bind");
        exit(EXIT_FAILURE);
    }
    if (listen(listener, 5) == -1) {
        perror("listen");
        exit(EXIT_FAILURE);
    }

    char buffer[MAX_BUFFER];
    while (1) {
        int client_socket = accept(listener, NULL, NULL);
        if (client_socket == -1) continue;

        while (1) {
            int bytes_recv = recv(client_socket, buffer, sizeof(buffer), 0);
            if (bytes_recv < 0) break;
            send(client_socket, buffer, bytes_recv, 0);
        }
        close(client_socket);
    }
    return 0;
}
