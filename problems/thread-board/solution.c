// Lời giải mẫu: mỗi client một luồng; bảng tin (mảng + bộ đếm) dùng chung, mọi truy cập nằm trong vùng khóa mutex.
#include <arpa/inet.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define BUF_SIZE 1024
#define MAX_MSG 1000
#define MAX_LEN 100

char msgs[MAX_MSG][MAX_LEN + 1];
int nmsg = 0;
pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;

// Số nguyên thập phân 1..max_digits chữ số (không dấu). Trả về -1 nếu sai.
static long parse_uint(const char *s, int max_digits) {
    size_t n = strlen(s);
    if (n < 1 || (int)n > max_digits) return -1;
    for (size_t i = 0; i < n; i++)
        if (s[i] < '0' || s[i] > '9') return -1;
    return atol(s);
}

static void send_str(int fd, const char *s) { send(fd, s, strlen(s), 0); }

// Xử lý một dòng. Trả về 1 nếu phải đóng kết nối (QUIT).
static int handle_line(int fd, char *line) {
    size_t n = strlen(line);
    if (n > 0 && line[n - 1] == '\r') line[--n] = 0;
    char out[256];
    if (!strcmp(line, "QUIT")) {
        send_str(fd, "BYE\n");
        return 1;
    }
    if (!strncmp(line, "POST ", 5)) {
        const char *text = line + 5;
        size_t len = strlen(text);
        if (len < 1 || len > MAX_LEN) {
            send_str(fd, "ERR BAD\n");
            return 0;
        }
        pthread_mutex_lock(&lock);
        if (nmsg >= MAX_MSG) {
            pthread_mutex_unlock(&lock);
            send_str(fd, "ERR FULL\n");
            return 0;
        }
        strcpy(msgs[nmsg], text);
        int id = ++nmsg;
        pthread_mutex_unlock(&lock);
        sprintf(out, "OK %d\n", id);
        send_str(fd, out);
    } else if (!strncmp(line, "GET ", 4)) {
        long id = parse_uint(line + 4, 6);
        if (id < 0) {
            send_str(fd, "ERR BAD\n");
            return 0;
        }
        pthread_mutex_lock(&lock);
        if (id < 1 || id > nmsg) {
            pthread_mutex_unlock(&lock);
            send_str(fd, "ERR NOT_FOUND\n");
            return 0;
        }
        sprintf(out, "MSG %ld %s\n", id, msgs[id - 1]);
        pthread_mutex_unlock(&lock);
        send_str(fd, out);
    } else if (!strcmp(line, "COUNT")) {
        pthread_mutex_lock(&lock);
        int c = nmsg;
        pthread_mutex_unlock(&lock);
        sprintf(out, "COUNT %d\n", c);
        send_str(fd, out);
    } else if (!strncmp(line, "LAST ", 5)) {
        long k = parse_uint(line + 5, 4);
        if (k < 1) {
            send_str(fd, "ERR BAD\n");
            return 0;
        }
        // Dựng cả khối phản hồi trong vùng khóa (ảnh chụp nhất quán), gửi sau khi đã mở khóa.
        char *block = malloc(MAX_MSG * (MAX_LEN + 16) + 64);
        pthread_mutex_lock(&lock);
        int m = nmsg < k ? nmsg : (int)k;
        int pos = sprintf(block, "OK %d\n", m);
        for (int i = 0; i < m; i++) {
            int id = nmsg - i;
            pos += sprintf(block + pos, "%d %s\n", id, msgs[id - 1]);
        }
        pthread_mutex_unlock(&lock);
        send(fd, block, pos, 0);
        free(block);
    } else {
        send_str(fd, "ERR BAD\n");
    }
    return 0;
}

void *client_thread(void *arg) {
    int fd = *(int *)arg;
    free(arg);
    char buf[BUF_SIZE];
    int len = 0, done = 0;
    while (!done) {
        int k = recv(fd, buf + len, BUF_SIZE - 1 - len, 0);
        if (k <= 0) break;
        len += k;
        buf[len] = 0;
        char *start = buf, *nl;
        while (!done && (nl = strchr(start, '\n')) != NULL) {
            *nl = 0;
            done = handle_line(fd, start);
            start = nl + 1;
        }
        len -= start - buf;
        memmove(buf, start, len);
        if (len == BUF_SIZE - 1) len = 0;
    }
    close(fd);
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 2) {
        printf("Usage: %s <port>\n", argv[0]);
        return 1;
    }
    int listener = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    int opt = 1;
    setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));
    struct sockaddr_in addr;
    addr.sin_family = AF_INET;
    addr.sin_port = htons(atoi(argv[1]));
    addr.sin_addr.s_addr = INADDR_ANY;
    if (bind(listener, (struct sockaddr *)&addr, sizeof(addr)) == -1) {
        perror("bind() failed");
        return 1;
    }
    if (listen(listener, 128) == -1) {
        perror("listen() failed");
        return 1;
    }
    while (1) {
        int fd = accept(listener, NULL, NULL);
        if (fd < 0) continue;
        int *arg = malloc(sizeof(int));
        *arg = fd;
        pthread_t tid;
        if (pthread_create(&tid, NULL, client_thread, arg) != 0) {
            free(arg);
            close(fd);
            continue;
        }
        pthread_detach(tid);
    }
}
