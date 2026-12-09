// SAI có chủ đích (một lỗi): chỉ trả vị trí và tài khoản khi QUIT, không trả khi client mất kết nối
// Bản đúng: bãi đỗ xe 20 vị trí, tối đa 32 client, mỗi client một luồng; vị trí và tài khoản được trả lại khi client rời đi.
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
#define NUMBER_OF_SLOTS 20
#define NUMBER_OF_ACCOUNTS 32

int slot_owner[NUMBER_OF_SLOTS + 1];
bool account_in_use[NUMBER_OF_ACCOUNTS];
pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
int number_of_clients = 0;

typedef struct {
    int account;
    int my_slot;
} Session;

int send_str(int client_socket, char *s) {
    return send(client_socket, s, strlen(s), MSG_NOSIGNAL);
}

// Trả về chỉ số tài khoản (0..31) nếu tên là user01..user32, ngược lại -1.
int find_account(char *name) {
    if (strlen(name) != 6 || strncmp(name, "user", 4) != 0) return -1;
    if (name[4] < '0' || name[4] > '9' || name[5] < '0' || name[5] > '9') return -1;
    int number = (name[4] - '0') * 10 + (name[5] - '0');
    if (number < 1 || number > NUMBER_OF_ACCOUNTS) return -1;
    return number - 1;
}

// Vị trí hợp lệ: 1-3 chữ số, giá trị 1..20. Trả về 0 nếu không hợp lệ.
int parse_slot(char *s) {
    int len = strlen(s);
    if (len < 1 || len > 3) return 0;
    int value = 0;
    for (int i = 0; i < len; i++) {
        if (s[i] < '0' || s[i] > '9') return 0;
        value = value * 10 + (s[i] - '0');
    }
    if (value < 1 || value > NUMBER_OF_SLOTS) return 0;
    return value;
}

// Xử lý một dòng lệnh (đã bỏ '\n'). Trả về false khi client gửi QUIT.
bool process_line(int client_socket, char *line, Session *session) {
    char *tok[4];
    int nt = 0;
    char *save = NULL;
    for (char *t = strtok_r(line, " ", &save); t != NULL && nt < 4; t = strtok_r(NULL, " ", &save)) tok[nt++] = t;
    char *cmd = nt > 0 ? tok[0] : "";
    char response[512];

    if (strcmp(cmd, "LOGIN") == 0 && nt == 3) {
        int account = find_account(tok[1]);
        if (account == -1 || strcmp(tok[2], "123456") != 0) {
            send_str(client_socket, "401 UNAUTHORIZED BAD_CREDENTIALS\n");
            return true;
        }
        if (session->account != -1) {
            send_str(client_socket, "409 CONFLICT ALREADY_LOGGED_IN\n");
            return true;
        }
        pthread_mutex_lock(&lock);
        if (account_in_use[account]) {
            pthread_mutex_unlock(&lock);
            send_str(client_socket, "409 CONFLICT ACCOUNT_IN_USE\n");
            return true;
        }
        usleep(1000);   // giả lập thời gian kiểm tra tài khoản
        account_in_use[account] = true;
        pthread_mutex_unlock(&lock);
        session->account = account;
        send_str(client_socket, "200 OK\n");
    }
    else if (strcmp(cmd, "LIST") == 0 && nt == 1) {
        if (session->account == -1) {
            send_str(client_socket, "401 UNAUTHORIZED NOT_LOGGED_IN\n");
            return true;
        }
        char list[400] = "";
        pthread_mutex_lock(&lock);
        for (int i = 1; i <= NUMBER_OF_SLOTS; i++) {
            snprintf(response, sizeof(response), "%d:%s%s", i, slot_owner[i] == -1 ? "FREE" : "OCCUPIED", i < NUMBER_OF_SLOTS ? "," : "");
            strcat(list, response);
        }
        pthread_mutex_unlock(&lock);
        snprintf(response, sizeof(response), "200 OK %s\n", list);
        send_str(client_socket, response);
    }
    else if (strcmp(cmd, "PARK") == 0 && nt == 2) {
        int slot = parse_slot(tok[1]);
        if (slot == 0) {
            send_str(client_socket, "400 BAD_REQUEST\n");
            return true;
        }
        if (session->account == -1) {
            send_str(client_socket, "401 UNAUTHORIZED NOT_LOGGED_IN\n");
            return true;
        }
        pthread_mutex_lock(&lock);
        if (session->my_slot != 0) {
            pthread_mutex_unlock(&lock);
            send_str(client_socket, "409 CONFLICT ALREADY_PARKED\n");
            return true;
        }
        if (slot_owner[slot] != -1) {
            pthread_mutex_unlock(&lock);
            send_str(client_socket, "409 CONFLICT SLOT_OCCUPIED\n");
            return true;
        }
        usleep(1000);   // giả lập thời gian ghi sổ
        slot_owner[slot] = session->account;
        session->my_slot = slot;
        pthread_mutex_unlock(&lock);
        snprintf(response, sizeof(response), "200 OK %d\n", slot);
        send_str(client_socket, response);
    }
    else if (strcmp(cmd, "LEAVE") == 0 && nt == 2) {
        int slot = parse_slot(tok[1]);
        if (slot == 0) {
            send_str(client_socket, "400 BAD_REQUEST\n");
            return true;
        }
        if (session->account == -1) {
            send_str(client_socket, "401 UNAUTHORIZED NOT_LOGGED_IN\n");
            return true;
        }
        pthread_mutex_lock(&lock);
        if (slot_owner[slot] == -1) {
            pthread_mutex_unlock(&lock);
            send_str(client_socket, "409 CONFLICT SLOT_FREE\n");
            return true;
        }
        if (slot_owner[slot] != session->account) {
            pthread_mutex_unlock(&lock);
            send_str(client_socket, "409 CONFLICT NOT_YOUR_SLOT\n");
            return true;
        }
        slot_owner[slot] = -1;
        session->my_slot = 0;
        pthread_mutex_unlock(&lock);
        snprintf(response, sizeof(response), "200 OK %d\n", slot);
        send_str(client_socket, response);
    }
    else if (strcmp(cmd, "MY_SLOT") == 0 && nt == 1) {
        if (session->account == -1) {
            send_str(client_socket, "401 UNAUTHORIZED NOT_LOGGED_IN\n");
            return true;
        }
        if (session->my_slot == 0) snprintf(response, sizeof(response), "200 OK NONE\n");
        else snprintf(response, sizeof(response), "200 OK %d\n", session->my_slot);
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
    Session session = {-1, 0};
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
            if (!process_line(client_socket, line_start, &session)) {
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
    if (quit) {
        if (session.my_slot != 0) slot_owner[session.my_slot] = -1;
        if (session.account != -1) account_in_use[session.account] = false;
    }
    number_of_clients--;
    pthread_mutex_unlock(&lock);
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s <port>\n", argv[0]);
        return 1;
    }
    for (int i = 0; i <= NUMBER_OF_SLOTS; i++) slot_owner[i] = -1;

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
            send_str(client_socket, "500 SERVER_ERROR SERVER_BUSY\n");
            close(client_socket);
            continue;
        }

        int *arg = malloc(sizeof(int));
        *arg = client_socket;
        pthread_t thread;
        pthread_create(&thread, NULL, handle_client, arg);
        pthread_detach(thread);
    }
    return 0;
}
