// SAI có chủ đích (một lỗi): chỉ bỏ '\n' (strcspn "\n"): tệp kịch bản kiểu Windows còn '\r' ở cuối lệnh
// Bản đúng: đọc kịch bản lệnh từ tệp, gửi từng lệnh, đọc đúng một dòng phản hồi và in "lệnh -> phản hồi".
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>

#define MAX_BUFFER 4096

char buffer[MAX_BUFFER];
int buffered_len = 0;

// Đọc một dòng (không gồm '\n') vào line. Trả về 0 nếu server đóng hoặc lỗi trước khi có đủ một dòng.
int read_line(int client_socket, char *line) {
    while (1) {
        char *line_end = memchr(buffer, '\n', buffered_len);
        if (line_end != NULL) {
            int len = line_end - buffer;
            memcpy(line, buffer, len);
            line[len] = '\0';
            buffered_len -= len + 1;
            memmove(buffer, line_end + 1, buffered_len);
            return 1;
        }
        if (buffered_len == MAX_BUFFER) return 0;
        int bytes_recv = recv(client_socket, buffer + buffered_len, MAX_BUFFER - buffered_len, 0);
        if (bytes_recv <= 0) return 0;
        buffered_len += bytes_recv;
    }
}

int main(int argc, char *argv[]) {
    if (argc != 4) {
        fprintf(stderr, "usage: %s <ip> <port> <script>\n", argv[0]);
        return 1;
    }
    FILE *script = fopen(argv[3], "r");
    if (script == NULL) {
        perror("fopen");
        exit(EXIT_FAILURE);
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

    char reply[MAX_BUFFER];
    if (!read_line(client_socket, reply)) {
        close(client_socket);
        return 0;
    }
    printf("* %s\n", reply);
    fflush(stdout);
    if (strncmp(reply, "100", 3) != 0) {
        close(client_socket);
        return 0;
    }

    char command[MAX_BUFFER];
    while (fgets(command, sizeof(command), script) != NULL) {
        command[strcspn(command, "\n")] = '\0';
        if (command[0] == '\0' || command[0] == '#') continue;

        char request[MAX_BUFFER + 2];
        int request_len = snprintf(request, sizeof(request), "%s\n", command);
        send(client_socket, request, request_len, MSG_NOSIGNAL);
        if (!read_line(client_socket, reply)) break;
        printf("%s -> %s\n", command, reply);
        fflush(stdout);
        if (strcmp(command, "QUIT") == 0) break;
    }

    fclose(script);
    close(client_socket);
    return 0;
}
