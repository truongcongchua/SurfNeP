// SAI có chủ đích (một lỗi): while (bytes_read = fread(...) > 0): độ ưu tiên toán tử, bytes_read chỉ là 0 hoặc 1
// Bản đúng: đọc tệp, PUT lên kho, GET lại và ghi ra stdout, rồi QUIT. Mọi lỗi: in ra stderr và thoát mã 1.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>

#define MAX_BLOB 65536
#define MAX_BUFFER (MAX_BLOB + 4096)

unsigned char buffer[MAX_BUFFER];
int buffered_len = 0;

// Gửi đủ n byte (send có thể gửi ít hơn yêu cầu).
int send_all(int client_socket, unsigned char *data, int n) {
    int sent = 0;
    while (sent < n) {
        int bytes_sent = send(client_socket, data + sent, n - sent, MSG_NOSIGNAL);
        if (bytes_sent <= 0) return -1;
        sent += bytes_sent;
    }
    return 0;
}

// Nhận thêm vào cuối bộ đệm. Trả về 0 nếu server đóng hoặc lỗi.
int fill(int client_socket) {
    if (buffered_len == MAX_BUFFER) return 0;
    int bytes_recv = recv(client_socket, buffer + buffered_len, MAX_BUFFER - buffered_len, 0);
    if (bytes_recv <= 0) return 0;
    buffered_len += bytes_recv;
    return 1;
}

// Đọc một dòng (không gồm '\n') vào line. Trả về 0 nếu server đóng trước khi có đủ một dòng.
int read_line(int client_socket, char *line, int size) {
    while (1) {
        unsigned char *line_end = memchr(buffer, '\n', buffered_len);
        if (line_end != NULL) {
            int len = line_end - buffer;
            if (len >= size) len = size - 1;
            memcpy(line, buffer, len);
            line[len] = '\0';
            int used = (line_end - buffer) + 1;
            buffered_len -= used;
            memmove(buffer, buffer + used, buffered_len);
            return 1;
        }
        if (!fill(client_socket)) return 0;
    }
}

int main(int argc, char *argv[]) {
    if (argc != 5) {
        fprintf(stderr, "usage: %s <ip> <port> <name> <file>\n", argv[0]);
        return 1;
    }
    FILE *f = fopen(argv[4], "rb");
    if (f == NULL) {
        perror("fopen");
        exit(EXIT_FAILURE);
    }
    static unsigned char data[MAX_BLOB + 1];
    int data_len = 0;
    int bytes_read;
    while (bytes_read = fread(data + data_len, 1, sizeof(data) - data_len, f) > 0) {
        data_len += bytes_read;
    }
    fclose(f);
    if (data_len > MAX_BLOB) {
        fprintf(stderr, "file too large\n");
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

    char line[1024];
    char command[128];

    int head_len = snprintf(command, sizeof(command), "PUT %s %d\n", argv[3], data_len);
    if (send_all(client_socket, (unsigned char*)command, head_len) == -1 || send_all(client_socket, data, data_len) == -1) {
        fprintf(stderr, "send failed\n");
        exit(EXIT_FAILURE);
    }
    if (!read_line(client_socket, line, sizeof(line)) || strcmp(line, "200 OK") != 0) {
        fprintf(stderr, "PUT failed: %s\n", line);
        exit(EXIT_FAILURE);
    }

    head_len = snprintf(command, sizeof(command), "GET %s\n", argv[3]);
    send_all(client_socket, (unsigned char*)command, head_len);
    if (!read_line(client_socket, line, sizeof(line)) || strncmp(line, "200 ", 4) != 0) {
        fprintf(stderr, "GET failed: %s\n", line);
        exit(EXIT_FAILURE);
    }
    int body_len = atoi(line + 4);
    while (buffered_len < body_len) {
        if (!fill(client_socket)) {
            fprintf(stderr, "connection closed before all data arrived\n");
            exit(EXIT_FAILURE);
        }
    }
    fwrite(buffer, 1, body_len, stdout);
    fflush(stdout);
    buffered_len -= body_len;
    memmove(buffer, buffer + body_len, buffered_len);

    send_all(client_socket, (unsigned char*)"QUIT\n", 5);
    read_line(client_socket, line, sizeof(line));
    close(client_socket);
    return 0;
}
