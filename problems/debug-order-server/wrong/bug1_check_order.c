// SAI có chủ đích (một lỗi): kiểm tra đăng nhập (401) trước số lượng (400): sai thứ tự 400 → 401 → 404 → 409
// Bản đúng: mỗi client một luồng, kho dùng chung có mutex, trạng thái đăng nhập riêng mỗi kết nối.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <pthread.h>

#define MAX_CLIENTS 32
#define MAX_BUFFER 2048
#define NUMBER_OF_PRODUCTS 3

typedef struct {
    char id[8];
    char name[16];
    long price;
    long quantity;
} Product;

Product products[NUMBER_OF_PRODUCTS] = {
    {"P01", "Mouse", 100000, 10},
    {"P02", "Keyboard", 200000, 20},
    {"P03", "Monitor", 2000000, 5},
};
pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
int number_of_clients = 0;

int send_str(int client_socket, char *s) {
    return send(client_socket, s, strlen(s), MSG_NOSIGNAL);
}

bool is_valid_user(char *name) {
    if (strlen(name) != 6 || strncmp(name, "user", 4) != 0) return false;
    if (name[4] < '0' || name[4] > '9' || name[5] < '0' || name[5] > '9') return false;
    int number = (name[4] - '0') * 10 + (name[5] - '0');
    return number >= 1 && number <= 32;
}

// Số lượng hợp lệ: 1-9 chữ số, giá trị >= 1. Trả về 0 nếu không hợp lệ.
long parse_quantity(char *s) {
    int len = strlen(s);
    if (len < 1 || len > 9) return 0;
    long value = 0;
    for (int i = 0; i < len; i++) {
        if (s[i] < '0' || s[i] > '9') return 0;
        value = value * 10 + (s[i] - '0');
    }
    return value;
}

int find_product(char *id) {
    for (int i = 0; i < NUMBER_OF_PRODUCTS; i++) {
        if (strcmp(products[i].id, id) == 0) return i;
    }
    return -1;
}

// Xử lý một dòng lệnh (đã bỏ '\n'). Trả về false khi client gửi QUIT.
bool process_line(int client_socket, char *line, bool *logged_in) {
    char *tok[4];
    int nt = 0;
    char *save = NULL;
    for (char *t = strtok_r(line, " ", &save); t != NULL && nt < 4; t = strtok_r(NULL, " ", &save)) tok[nt++] = t;
    char *cmd = nt > 0 ? tok[0] : "";
    char response[256];

    if (strcmp(cmd, "LOGIN") == 0 && nt == 2) {
        if (is_valid_user(tok[1])) {
            *logged_in = true;
            send_str(client_socket, "200 OK\n");
        }
        else {
            send_str(client_socket, "403 INVALID_ACCOUNT\n");
        }
    }
    else if (strcmp(cmd, "LIST") == 0 && nt == 1) {
        if (!*logged_in) {
            send_str(client_socket, "401 NOT_LOGGED_IN\n");
            return true;
        }
        char all[1024] = "200 OK\n";
        pthread_mutex_lock(&lock);
        for (int i = 0; i < NUMBER_OF_PRODUCTS; i++) {
            snprintf(response, sizeof(response), "%s|%s|%ld|%ld\n", products[i].id, products[i].name, products[i].price, products[i].quantity);
            strcat(all, response);
        }
        pthread_mutex_unlock(&lock);
        strcat(all, "END\n");
        send_str(client_socket, all);
    }
    else if (strcmp(cmd, "ORDER") == 0 && nt == 3) {
        if (!*logged_in) {
            send_str(client_socket, "401 NOT_LOGGED_IN\n");
            return true;
        }
        long quantity = parse_quantity(tok[2]);
        if (quantity == 0) {
            send_str(client_socket, "400 BAD_REQUEST\n");
            return true;
        }
        int index = find_product(tok[1]);
        if (index == -1) {
            send_str(client_socket, "404 PRODUCT_NOT_FOUND\n");
            return true;
        }
        pthread_mutex_lock(&lock);
        if (quantity > products[index].quantity) {
            pthread_mutex_unlock(&lock);
            send_str(client_socket, "409 INSUFFICIENT_STOCK\n");
            return true;
        }
        usleep(2000);   // giả lập thời gian xử lý đơn hàng
        products[index].quantity -= quantity;
        long total = quantity * products[index].price;
        pthread_mutex_unlock(&lock);
        snprintf(response, sizeof(response), "200 OK %ld\n", total);
        send_str(client_socket, response);
    }
    else if (strcmp(cmd, "QUIT") == 0 && nt == 1) {
        send_str(client_socket, "200 OK\n");
        return false;
    }
    else {
        send_str(client_socket, "400 BAD_REQUEST\n");
    }
    return true;
}

void *handle_client(void *arg) {
    int client_socket = *(int*)arg;
    free(arg);
    char buffer[MAX_BUFFER];
    int buffered_len = 0;
    bool logged_in = false;
    bool quit = false;

    while (!quit) {
        int bytes_recv = recv(client_socket, buffer + buffered_len, sizeof(buffer) - buffered_len - 1, 0);
        if (bytes_recv <= 0) break;
        buffered_len += bytes_recv;
        buffer[buffered_len] = '\0';

        char *line_start = buffer;
        char *line_end;
        while ((line_end = strchr(line_start, '\n')) != NULL) {
            *line_end = '\0';
            if (line_end > line_start && line_end[-1] == '\r') line_end[-1] = '\0';
            if (!process_line(client_socket, line_start, &logged_in)) {
                quit = true;
                break;
            }
            line_start = line_end + 1;
        }

        buffered_len -= (line_start - buffer);
        memmove(buffer, line_start, buffered_len);
    }

    close(client_socket);
    pthread_mutex_lock(&lock);
    number_of_clients--;
    pthread_mutex_unlock(&lock);
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s <port>\n", argv[0]);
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
    if (listen(listener, 64) == -1) {
        perror("listen");
        exit(EXIT_FAILURE);
    }

    while (1) {
        int client_socket = accept(listener, NULL, NULL);
        if (client_socket == -1) continue;

        pthread_mutex_lock(&lock);
        bool full = (number_of_clients >= MAX_CLIENTS);
        if (!full) number_of_clients++;
        pthread_mutex_unlock(&lock);

        if (full) {
            send_str(client_socket, "503 SERVER_BUSY\n");
            close(client_socket);
            continue;
        }
        send_str(client_socket, "200 OK\n");

        int *arg = malloc(sizeof(int));
        *arg = client_socket;
        pthread_t thread;
        pthread_create(&thread, NULL, handle_client, arg);
        pthread_detach(thread);
    }
    return 0;
}
