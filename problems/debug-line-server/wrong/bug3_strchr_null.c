// SAI có chủ đích (một lỗi): không kiểm tra strchr trả NULL khi dòng chưa đủ: SIGSEGV
// Bản đúng: server lặp, ghép dòng từ luồng TCP, trả lời LIST / GET <id> / QUIT.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>

#define MAX_BUFFER 2048

typedef struct {
    char id[8];
    char name[16];
    long price;
    int quantity;
} Product;

Product products[] = {
    {"P01", "Mouse", 100000, 10},
    {"P02", "Keyboard", 200000, 20},
    {"P03", "Monitor", 2000000, 5},
};
int number_of_products = 3;

int send_str(int client_socket, char *s) {
    return send(client_socket, s, strlen(s), 0);
}

// Xử lý một dòng lệnh (đã bỏ '\n'). Trả về false khi client gửi QUIT.
bool process_line(int client_socket, char *line) {
    char response[256];
    if (strcmp(line, "LIST") == 0) {
        send_str(client_socket, "200 OK\n");
        for (int i = 0; i < number_of_products; i++) {
            snprintf(response, sizeof(response), "%s|%s|%ld|%d\n", products[i].id, products[i].name, products[i].price, products[i].quantity);
            send_str(client_socket, response);
        }
        send_str(client_socket, "END\n");
    }
    else if (strncmp(line, "GET ", 4) == 0 && line[4] != '\0' && strchr(line + 4, ' ') == NULL) {
        char *id = line + 4;
        for (int i = 0; i < number_of_products; i++) {
            if (strcmp(products[i].id, id) == 0) {
                snprintf(response, sizeof(response), "200 OK %s|%s|%ld|%d\n", products[i].id, products[i].name, products[i].price, products[i].quantity);
                send_str(client_socket, response);
                return true;
            }
        }
        send_str(client_socket, "404 NOT_FOUND\n");
    }
    else if (strcmp(line, "QUIT") == 0) {
        send_str(client_socket, "BYE\n");
        return false;
    }
    else {
        send_str(client_socket, "400 BAD_REQUEST\n");
    }
    return true;
}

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

    while (1) {
        int client_socket = accept(listener, NULL, NULL);
        if (client_socket == -1) continue;

        char buffer[MAX_BUFFER];
        int buffered_len = 0;
        bool quit = false;
        while (!quit) {
            int bytes_recv = recv(client_socket, buffer + buffered_len, sizeof(buffer) - buffered_len - 1, 0);
            if (bytes_recv <= 0) break;
            buffered_len += bytes_recv;
            buffer[buffered_len] = '\0';

            char *line_start = buffer;
            char *line_end;
            while (line_start < buffer + buffered_len) {
                line_end = strchr(line_start, '\n');
                *line_end = '\0';
                if (line_end > line_start && line_end[-1] == '\r') line_end[-1] = '\0';
                if (!process_line(client_socket, line_start)) {
                    quit = true;
                    break;
                }
                line_start = line_end + 1;
            }

            buffered_len -= (line_start - buffer);
            memmove(buffer, line_start, buffered_len);
        }
        close(client_socket);
    }
    return 0;
}
