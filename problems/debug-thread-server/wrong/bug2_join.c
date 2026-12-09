// SAI có chủ đích (một lỗi): pthread_join ngay sau pthread_create: vòng accept bị chặn tới khi client đó xong
// Bản đúng: mỗi client một luồng detach; fd truyền bằng vùng nhớ riêng (malloc); client đóng thì close và gỡ khỏi danh sách.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <pthread.h>
#include <arpa/inet.h>
#include <sys/socket.h>

int clients[55];
pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
int number_of_client;

void *handle_client(void *arg);

void add_client(int client_socket) {
    clients[number_of_client] = client_socket;
    number_of_client++;
}

void remove_client(int client_socket) {
    for (int i = 0; i < number_of_client; i++) {
        if (clients[i] == client_socket) {
            clients[i] = clients[number_of_client - 1];
            number_of_client--;
            break;
        }
    }
}

int main(int argc, char *argv[]) {
    if (argc != 2) {
        printf("Usage: %s <port>\n", argv[0]);
        return 1;
    }
    number_of_client = 0;
    int listener = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);

    struct sockaddr_in addr;
    addr.sin_family = AF_INET;
    addr.sin_port = htons(atoi(argv[1]));
    addr.sin_addr.s_addr = INADDR_ANY;
    if (bind(listener, (struct sockaddr*)&addr, sizeof(addr)) == -1) {
        close(listener);
        exit(EXIT_FAILURE);
    }

    listen(listener, 50);
    
    while (1) {
        int client_socket = accept(listener, NULL, NULL);
        if (client_socket == -1) continue;
        int* arg = malloc(sizeof(int));
        *arg = client_socket;
        pthread_mutex_lock(&lock);
        add_client(client_socket);
        pthread_mutex_unlock(&lock);
        pthread_t thread;
        pthread_create(&thread, NULL, handle_client, arg);
        pthread_join(thread, NULL);
    }
    return 0;
}

void *handle_client(void *arg) {
    int client_socket = *(int*)arg;
    free(arg);
    char buffer[1024];
    char response[1024];
    while (1) {
        int bytes_recv = recv(client_socket, buffer, sizeof(buffer) - 1, 0);
        if (bytes_recv <= 0) {
            break;
        }
        buffer[bytes_recv] = '\0';
        send(client_socket, buffer, bytes_recv, 0);
    }

    pthread_mutex_lock(&lock);
    remove_client(client_socket);
    pthread_mutex_unlock(&lock);

    close(client_socket);

    return NULL;
}
