// SAI có chủ đích (một lỗi): recv trả 0 (client đóng) vẫn coi là thành công: không close, không gỡ khỏi danh sách
// Bản đúng: echo server dùng select; fd_set dựng lại mỗi vòng, max_fd cập nhật, client đóng thì close và gỡ khỏi danh sách.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <sys/select.h>

int main(int argc, char *argv[]) {
    if (argc != 2) {
        printf("Usage: %s <port>\n", argv[0]);
        return 1;
    }
    int listener = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    struct sockaddr_in addr;
    addr.sin_family = AF_INET;
    addr.sin_port = htons(atoi(argv[1]));
    addr.sin_addr.s_addr = INADDR_ANY;
    bind(listener, (struct sockaddr*)& addr, sizeof(addr));
    listen(listener, 64);

    fd_set read_fds;
    int client_list[50] = {0};
    int number_of_clients = 0;
    int max_fd = listener;

    while (1) {
        FD_ZERO(&read_fds);
        FD_SET(listener, &read_fds);
        for (int i = 0; i < number_of_clients; i++) {
            FD_SET(client_list[i], &read_fds);
        }

        int active = select(max_fd + 1, &read_fds, NULL, NULL, NULL);

        if (active > 0) {
            if (FD_ISSET(listener, &read_fds)) {
                int client = accept(listener, NULL, NULL);
                if (client != -1 && number_of_clients < 50) {
                    client_list[number_of_clients] = client;
                    number_of_clients++;
                    if (client > max_fd) max_fd = client;
                }
                else if (client != -1) {
                    close(client);
                }
            }

            for (int i = 0; i < number_of_clients; i++) {
                int client = client_list[i];
                if (FD_ISSET(client, &read_fds)) {
                    char buffer[1024];
                    int bytes_recv = recv(client, buffer, sizeof(buffer) - 1, 0);
                    if (bytes_recv >= 0) {
                        buffer[bytes_recv] = '\0';
                        send(client, buffer, bytes_recv, 0);
                    }
                    else {
                        close(client);
                        client_list[i] = client_list[number_of_clients - 1];
                        number_of_clients--;
                        i--;
                    }
                }
            }
        }
        else {
            break;
        }
    }
    return 0;
}
