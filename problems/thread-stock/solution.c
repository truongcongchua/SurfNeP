// Lời giải mẫu: kho vé `stock` dùng chung; "kiểm tra còn đủ" và "trừ kho" nằm trong MỘT lần khóa mutex.
// Mỗi luồng giữ biến mine riêng (cục bộ). send() luôn ở ngoài vùng khóa.
#include <arpa/inet.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define BUF_SIZE 4096

int stock;
pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;

static int parse_qty(const char *s) {
    int n = strlen(s);
    if (n < 1 || n > 4) return -1;
    int v = 0;
    for (int i = 0; i < n; i++) {
        if (s[i] < '0' || s[i] > '9') return -1;
        v = v * 10 + (s[i] - '0');
    }
    return v >= 1 ? v : -1;
}

static int buy(int k, int *left) {
    int ok = 0;
    pthread_mutex_lock(&lock);
    if (stock >= k) {
        usleep(1000);          // giả lập hỏi cơ sở dữ liệu: khoảng hở giữa "kiểm tra" và "trừ"
        stock -= k;
        ok = 1;
    }
    *left = stock;
    pthread_mutex_unlock(&lock);
    return ok;
}

static int read_stock(void) {
    pthread_mutex_lock(&lock);
    int v = stock;
    pthread_mutex_unlock(&lock);
    return v;
}

// Xử lý một dòng. Trả về 1 nếu phải đóng client (QUIT).
static int handle_line(int fd, char *line, int *mine) {
    int n = strlen(line);
    if (n > 0 && line[n - 1] == '\r') line[n - 1] = 0;
    char out[64];
    if (strcmp(line, "QUIT") == 0) {
        send(fd, "BYE\n", 4, 0);
        return 1;
    }
    if (strcmp(line, "LEFT") == 0) {
        sprintf(out, "LEFT %d\n", read_stock());
    } else if (strcmp(line, "MINE") == 0) {
        sprintf(out, "MINE %d\n", *mine);
    } else if (strncmp(line, "BUY ", 4) == 0 && parse_qty(line + 4) > 0) {
        int k = parse_qty(line + 4), left;
        if (buy(k, &left)) {
            *mine += k;
            sprintf(out, "OK %d\n", left);
        } else {
            strcpy(out, "SOLDOUT\n");
        }
    } else {
        strcpy(out, "ERR\n");
    }
    send(fd, out, strlen(out), 0);
    return 0;
}

void *client_thread(void *arg) {
    int fd = *(int *)arg;
    free(arg);
    char buf[BUF_SIZE];
    int len = 0, done = 0, mine = 0;
    while (!done) {
        int k = recv(fd, buf + len, BUF_SIZE - 1 - len, 0);
        if (k <= 0) break;
        len += k;
        buf[len] = 0;
        char *start = buf, *nl;
        while (!done && (nl = strchr(start, '\n')) != NULL) {
            *nl = 0;
            done = handle_line(fd, start, &mine);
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
    if (argc != 3) {
        printf("Usage: %s <port> <S>\n", argv[0]);
        return 1;
    }
    stock = atoi(argv[2]);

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
