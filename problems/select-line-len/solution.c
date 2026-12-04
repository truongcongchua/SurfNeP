// Lời giải mẫu: select + bộ đệm RIÊNG cho mỗi client; cắt từng dòng trong bộ đệm, trả "LEN <n>".
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <sys/select.h>

#define MAX_CLIENTS 512
#define BUF_SIZE 4096

typedef struct {
    int fd;
    char buf[BUF_SIZE];
    size_t len;      // số byte đang giữ trong buf (có thể là nửa dòng)
} Client;

static Client clients[MAX_CLIENTS];
static int number_of_clients = 0;

static void remove_client(int i) {
    close(clients[i].fd);
    clients[i] = clients[number_of_clients - 1];
    number_of_clients--;
}

int main(int argc, char *argv[]) {
    if (argc != 2) {
        printf("Usage: %s <port>\n", argv[0]);
        return 1;
    }
    int listener = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    int opt = 1;
    setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));
    struct sockaddr_in server_addr;
    server_addr.sin_family = AF_INET;
    server_addr.sin_port = htons(atoi(argv[1]));
    server_addr.sin_addr.s_addr = INADDR_ANY;
    if (bind(listener, (struct sockaddr *)&server_addr, sizeof(server_addr)) == -1) {
        perror("bind() failed");
        return 1;
    }
    if (listen(listener, 64) == -1) {
        perror("listen() failed");
        return 1;
    }

    fd_set read_fds;
    while (1) {
        FD_ZERO(&read_fds);
        FD_SET(listener, &read_fds);
        int max_fd = listener;
        for (int i = 0; i < number_of_clients; i++) {
            FD_SET(clients[i].fd, &read_fds);
            if (clients[i].fd > max_fd) max_fd = clients[i].fd;
        }
        if (select(max_fd + 1, &read_fds, NULL, NULL, NULL) < 0) {
            continue;
        }
        if (FD_ISSET(listener, &read_fds)) {
            int fd = accept(listener, NULL, NULL);
            if (fd >= 0 && number_of_clients < MAX_CLIENTS && fd < FD_SETSIZE) {
                clients[number_of_clients].fd = fd;
                clients[number_of_clients].len = 0;
                number_of_clients++;
            } else if (fd >= 0) {
                close(fd);
            }
        }
        for (int i = 0; i < number_of_clients; i++) {
            Client *c = &clients[i];
            if (!FD_ISSET(c->fd, &read_fds)) continue;
            // nối dữ liệu mới vào SAU phần dở dang của chính client này
            ssize_t n = recv(c->fd, c->buf + c->len, BUF_SIZE - c->len, 0);
            if (n <= 0) {
                remove_client(i);
                i--;
                continue;
            }
            c->len += n;
            // cắt từng dòng hoàn chỉnh
            size_t start = 0;
            char *nl;
            while ((nl = memchr(c->buf + start, '\n', c->len - start)) != NULL) {
                size_t line_len = nl - (c->buf + start);
                if (line_len > 0 && c->buf[start + line_len - 1] == '\r') line_len--;
                char reply[32];
                int m = sprintf(reply, "LEN %zu\n", line_len);
                send(c->fd, reply, m, 0);
                start = (nl - c->buf) + 1;
            }
            // giữ lại phần dở dang cho lần sau
            c->len -= start;
            memmove(c->buf, c->buf + start, c->len);
        }
    }
    return 0;
}
