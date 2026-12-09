// SAI có chủ đích (một lỗi): ghi accounts.txt trước khi kiểm tra tên đã tồn tại: REGISTER bị từ chối vẫn ghi vào tệp
// Bản đúng: server tài khoản (REGISTER / LOGIN / LOGOUT / WHOAMI / QUIT), tối đa N client, mỗi client một luồng.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <pthread.h>

#define MAX_ACCOUNTS 1000
#define MAX_BUFFER 2048

typedef struct {
    char user[40];
    char pass[40];
    bool in_use;
} Account;

Account accounts[MAX_ACCOUNTS];
int number_of_accounts = 0;
int number_of_clients = 0;
int limit = 0;
pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;

int init_accounts(char *filename) {
    FILE *f = fopen(filename, "r");
    if (f == NULL) return 0;
    int count = 0;
    while (count < MAX_ACCOUNTS && fscanf(f, "%39s %39s", accounts[count].user, accounts[count].pass) == 2) {
        count++;
    }
    fclose(f);
    return count;
}

int append_account_to_file(char *filename, char *user, char *pass) {
    FILE *f = fopen(filename, "a");
    if (f == NULL) return 0;
    fprintf(f, "%s %s\n", user, pass);
    fflush(f);
    fclose(f);
    return 1;
}

int send_str(int client_socket, char *s) {
    return send(client_socket, s, strlen(s), MSG_NOSIGNAL);
}

int find_account(char *user) {
    for (int i = 0; i < number_of_accounts; i++) {
        if (strcmp(user, accounts[i].user) == 0) return i;
    }
    return -1;
}

bool is_valid_user(char *username) {
    int len = strlen(username);
    if (len < 1 || len > 32) return false;
    for (int i = 0; i < len; i++) {
        char ch = username[i];
        bool is_letter = (ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z');
        bool is_digit = (ch >= '0' && ch <= '9');
        if (!(is_letter || is_digit)) return false;
    }
    return true;
}

bool is_valid_pass(char *pass) {
    int len = strlen(pass);
    if (len < 4 || len > 32) return false;
    for (int i = 0; i < len; i++) {
        unsigned char ch = (unsigned char)pass[i];
        if (ch < 0x21 || ch > 0x7E) return false;
    }
    return true;
}

// Xử lý một dòng lệnh (đã bỏ '\n'). *session_acc là chỉ số tài khoản của phiên (-1: chưa đăng nhập).
// Trả về false khi client gửi QUIT.
bool process_line(int client_socket, char *line, int *session_acc) {
    char cmd[16] = "", p1[64] = "", p2[64] = "", p3[64] = "";
    int n = sscanf(line, "%15s %63s %63s %63s", cmd, p1, p2, p3);
    char response[128];

    if (n < 1) {
        send_str(client_socket, "999 UNKNOWN ERROR\n");
    }
    else if (strcmp(cmd, "REGISTER") == 0) {
        if (n != 3 || !is_valid_user(p1) || !is_valid_pass(p2)) {
            send_str(client_socket, "201 INVALID\n");
            return true;
        }
        append_account_to_file("accounts.txt", p1, p2);
        pthread_mutex_lock(&lock);
        if (find_account(p1) != -1) {
            pthread_mutex_unlock(&lock);
            send_str(client_socket, "200 USERNAME IN USE\n");
            return true;
        }
        usleep(1000);   // giả lập thời gian ghi sổ
        strcpy(accounts[number_of_accounts].user, p1);
        strcpy(accounts[number_of_accounts].pass, p2);
        accounts[number_of_accounts].in_use = false;
        number_of_accounts++;
        pthread_mutex_unlock(&lock);
        send_str(client_socket, "100 OK\n");
    }
    else if (strcmp(cmd, "LOGIN") == 0) {
        if (n != 3 || !is_valid_user(p1) || !is_valid_pass(p2)) {
            send_str(client_socket, "201 INVALID\n");
            return true;
        }
        if (*session_acc != -1) {
            send_str(client_socket, "207 ALREADY LOGGED IN\n");
            return true;
        }
        pthread_mutex_lock(&lock);
        int acc = find_account(p1);
        if (acc == -1 || strcmp(p2, accounts[acc].pass) != 0) {
            pthread_mutex_unlock(&lock);
            send_str(client_socket, "203 DENIED\n");
            return true;
        }
        if (accounts[acc].in_use) {
            pthread_mutex_unlock(&lock);
            send_str(client_socket, "207 ALREADY LOGGED IN\n");
            return true;
        }
        usleep(1000);   // giả lập thời gian kiểm tra
        accounts[acc].in_use = true;
        pthread_mutex_unlock(&lock);
        *session_acc = acc;
        snprintf(response, sizeof(response), "100 OK %s\n", p1);
        send_str(client_socket, response);
    }
    else if (strcmp(cmd, "LOGOUT") == 0) {
        if (n != 1) {
            send_str(client_socket, "201 INVALID\n");
            return true;
        }
        if (*session_acc == -1) {
            send_str(client_socket, "204 LOGIN FIRST\n");
            return true;
        }
        pthread_mutex_lock(&lock);
        accounts[*session_acc].in_use = false;
        pthread_mutex_unlock(&lock);
        *session_acc = -1;
        send_str(client_socket, "100 OK\n");
    }
    else if (strcmp(cmd, "WHOAMI") == 0) {
        if (n != 1) {
            send_str(client_socket, "201 INVALID\n");
            return true;
        }
        if (*session_acc == -1) {
            send_str(client_socket, "204 LOGIN FIRST\n");
            return true;
        }
        snprintf(response, sizeof(response), "100 OK %s\n", accounts[*session_acc].user);
        send_str(client_socket, response);
    }
    else if (strcmp(cmd, "QUIT") == 0) {
        if (n != 1) {
            send_str(client_socket, "201 INVALID\n");
            return true;
        }
        send_str(client_socket, "100 OK\n");
        return false;
    }
    else {
        send_str(client_socket, "999 UNKNOWN ERROR\n");
    }
    return true;
}

void *handle_client(void *arg) {
    int client_socket = *(int*)arg;
    free(arg);
    char buffer[MAX_BUFFER];
    int buffered_len = 0;
    int session_acc = -1;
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
            if (!process_line(client_socket, line_start, &session_acc)) {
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
    if (session_acc != -1) accounts[session_acc].in_use = false;
    number_of_clients--;
    pthread_mutex_unlock(&lock);
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <port> <N>\n", argv[0]);
        return 1;
    }
    limit = atoi(argv[2]);
    number_of_accounts = init_accounts("accounts.txt");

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
        bool full = (number_of_clients >= limit);
        if (!full) number_of_clients++;
        pthread_mutex_unlock(&lock);

        if (full) {
            send_str(client_socket, "500 FULL\n");
            close(client_socket);
            continue;
        }
        send_str(client_socket, "100 OK WELCOME\n");

        int *arg = malloc(sizeof(int));
        *arg = client_socket;
        pthread_t thread;
        pthread_create(&thread, NULL, handle_client, arg);
        pthread_detach(thread);
    }
    return 0;
}
