// Lời giải mẫu: mỗi client một luồng; bộ đếm active dùng chung được bảo vệ bằng mutex.
#include <arpa/inet.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define BUF_SIZE 4096

int limit;
int active = 0;  // số client đang kết nối (dùng chung giữa các luồng)
pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;

static int count_now(void) {
    pthread_mutex_lock(&lock);
    int n = active;
    pthread_mutex_unlock(&lock);
    return n;
}

// Xử lý một dòng. Trả về 1 nếu phải đóng client (QUIT).
static int handle_line(int fd, char *line) {
    int n = strlen(line);
    if (n > 0 && line[n - 1] == '\r') line[n - 1] = 0;
    char out[BUF_SIZE + 16];
    if (strcmp(line, "QUIT") == 0) {
        send(fd, "BYE\n", 4, 0);
        return 1;
    }
    if (strcmp(line, "COUNT") == 0) sprintf(out, "COUNT %d\n", count_now());
    else sprintf(out, "ECHO %s\n", line);
    send(fd, out, strlen(out), 0);
    return 0;
}

void *client_thread(void *arg) {
    int fd = *(int *)arg;
    free(arg);
    char buf[BUF_SIZE];
    int len = 0, done = 0;
    send(fd, "WELCOME\n", 8, 0);
    while (!done) {
        int k = recv(fd, buf + len, BUF_SIZE - 1 - len, 0);
        if (k <= 0) break;  // client đóng (0) hoặc lỗi (-1)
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
    pthread_mutex_lock(&lock);   // trả chỗ TRƯỚC khi close: client thấy đóng thì chỗ đã trống
    active--;
    pthread_mutex_unlock(&lock);
    close(fd);
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        printf("Usage: %s <port> <N>\n", argv[0]);
        return 1;
    }
    limit = atoi(argv[2]);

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
    if (listen(listener, 64) == -1) {
        perror("listen() failed");
        return 1;
    }

    while (1) {
        int fd = accept(listener, NULL, NULL);
        if (fd < 0) continue;
        pthread_mutex_lock(&lock);
        int full = active >= limit;
        if (!full) active++;   // giữ chỗ ngay trong luồng chính, trước khi tạo luồng
        pthread_mutex_unlock(&lock);
        if (full) {
            send(fd, "FULL\n", 5, 0);
            close(fd);
            continue;
        }
        int *arg = malloc(sizeof(int));
        *arg = fd;
        pthread_t tid;
        if (pthread_create(&tid, NULL, client_thread, arg) != 0) {
            pthread_mutex_lock(&lock);
            active--;
            pthread_mutex_unlock(&lock);
            free(arg);
            close(fd);
            continue;
        }
        pthread_detach(tid);
    }
}
