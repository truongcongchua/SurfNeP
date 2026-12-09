// SAI có chủ đích (một lỗi): sau EOF của stdin chờ luồng nhận (pthread_join): treo khi server không đóng kết nối
// Bản đúng: luồng phụ nhận từ server và in ra stdout; luồng chính đọc bàn phím và gửi; server đóng thì exit(0) cả tiến trình.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <pthread.h>
#define MAX_BUFFER 1024

void *handle_recv_message(void *arg) {
    int client_socket = *(int*)arg;
    free(arg);
    char buffer[MAX_BUFFER];
    while (1) {
        memset(buffer, 0, sizeof(buffer));
        int bytes_recv = recv(client_socket, buffer, sizeof(buffer) - 1, MSG_NOSIGNAL);
        if (bytes_recv <= 0) exit(0);
        fwrite(buffer, sizeof(char), bytes_recv, stdout);
        fflush(stdout);
    }
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        printf("Usage: %s <ip> <port>\n", argv[0]);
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

    int *arg = malloc(sizeof(int));
    *arg = client_socket;

    pthread_t recv_thread;
    pthread_create(&recv_thread, NULL, handle_recv_message, arg);
    char buffer[MAX_BUFFER];
    ssize_t bytes_read;
    while (1) {
        memset(buffer, 0, sizeof(buffer));
        if ((bytes_read = read(STDIN_FILENO, buffer, sizeof(buffer))) <= 0) break;
        int bytes_send = send(client_socket, buffer, bytes_read, MSG_NOSIGNAL);
        if (bytes_send <= 0) break;
    }
    pthread_join(recv_thread, NULL);
    close(client_socket);
    return 0;
}
