// Sai có chủ đích: mỗi client một luồng nhưng KHÔNG khoá mutex quanh kiểm tra-rồi-trừ kho (race condition).
// usleep chỉ làm lỗi lộ ra ổn định thay vì phụ thuộc may rủi.
#include <arpa/inet.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define MAX_CLIENTS 32
#define NPROD 3

static const char *pid[NPROD] = {"P01", "P02", "P03"};
static const char *pname[NPROD] = {"Mouse", "Keyboard", "Monitor"};
static const long price[NPROD] = {100000, 200000, 2000000};
static long stock[NPROD] = {10, 20, 5};
static int nclients;
static pthread_mutex_t count_lock = PTHREAD_MUTEX_INITIALIZER;

static void reply(int fd, const char *s) {
    send(fd, s, strlen(s), 0);
    send(fd, "\n", 1, 0);
}

static int valid_user(const char *s) {
    if (strlen(s) != 6 || strncmp(s, "user", 4) != 0) return 0;
    if (s[4] < '0' || s[4] > '9' || s[5] < '0' || s[5] > '9') return 0;
    int n = (s[4] - '0') * 10 + (s[5] - '0');
    return n >= 1 && n <= 32;
}

static long parse_qty(const char *s) {
    size_t len = strlen(s);
    if (len < 1 || len > 9) return 0;
    long v = 0;
    for (size_t i = 0; i < len; i++) {
        if (s[i] < '0' || s[i] > '9') return 0;
        v = v * 10 + (s[i] - '0');
    }
    return v;
}

static int find_product(const char *id) {
    for (int i = 0; i < NPROD; i++)
        if (strcmp(id, pid[i]) == 0) return i;
    return -1;
}

static void *serve(void *arg) {
    int fd = (int)(long)arg, logged_in = 0;
    char buf[4096];
    size_t len = 0;
    reply(fd, "200 OK");
    for (;;) {
        ssize_t k = recv(fd, buf + len, sizeof buf - 1 - len, 0);
        if (k <= 0) break;
        len += (size_t)k;
        buf[len] = 0;
        char *start = buf, *nl;
        int quit = 0;
        while (!quit && (nl = strchr(start, '\n'))) {
            *nl = 0;
            char *line = start;
            start = nl + 1;
            size_t n = strlen(line);
            if (n && line[n - 1] == '\r') line[--n] = 0;
            char *tok[4], *save = NULL, out[512];
            int nt = 0;
            for (char *t = strtok_r(line, " ", &save); t && nt < 4; t = strtok_r(NULL, " ", &save)) tok[nt++] = t;
            const char *cmd = nt ? tok[0] : "";
            if (nt == 2 && !strcmp(cmd, "LOGIN")) {
                if (valid_user(tok[1])) {
                    logged_in = 1;
                    reply(fd, "200 OK");
                } else reply(fd, "403 INVALID_ACCOUNT");
            } else if (nt == 1 && !strcmp(cmd, "LIST")) {
                if (!logged_in) reply(fd, "401 NOT_LOGGED_IN");
                else {
                    char all[512] = "200 OK\n";
                    for (int i = 0; i < NPROD; i++) {
                        snprintf(out, sizeof out, "%s|%s|%ld|%ld\n", pid[i], pname[i], price[i], stock[i]);
                        strcat(all, out);
                    }
                    strcat(all, "END");
                    reply(fd, all);
                }
            } else if (nt == 3 && !strcmp(cmd, "ORDER")) {
                long q = parse_qty(tok[2]);
                int p = find_product(tok[1]);
                if (q == 0) reply(fd, "400 BAD_REQUEST");
                else if (!logged_in) reply(fd, "401 NOT_LOGGED_IN");
                else if (p < 0) reply(fd, "404 PRODUCT_NOT_FOUND");
                else if (q > stock[p]) reply(fd, "409 INSUFFICIENT_STOCK");
                else {
                    long cur = stock[p];  // đọc
                    usleep(2000);          // luồng khác chen vào đây
                    stock[p] = cur - q;    // ghi đè bằng giá trị cũ
                    snprintf(out, sizeof out, "200 OK %ld", q * price[p]);
                    reply(fd, out);
                }
            } else if (nt == 1 && !strcmp(cmd, "QUIT")) {
                reply(fd, "200 OK");
                quit = 1;
            } else reply(fd, "400 BAD_REQUEST");
        }
        if (quit) break;
        len -= (size_t)(start - buf);
        memmove(buf, start, len);
    }
    close(fd);
    pthread_mutex_lock(&count_lock);
    nclients--;
    pthread_mutex_unlock(&count_lock);
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 2) return 1;
    int ls = socket(AF_INET, SOCK_STREAM, 0), yes = 1;
    setsockopt(ls, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes);
    struct sockaddr_in addr = {0};
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_ANY);
    addr.sin_port = htons(atoi(argv[1]));
    if (bind(ls, (struct sockaddr *)&addr, sizeof addr) < 0 || listen(ls, 64) < 0) return 1;
    for (;;) {
        int fd = accept(ls, NULL, NULL);
        if (fd < 0) continue;
        pthread_mutex_lock(&count_lock);
        int full = nclients >= MAX_CLIENTS;
        if (!full) nclients++;
        pthread_mutex_unlock(&count_lock);
        if (full) {
            reply(fd, "503 SERVER_BUSY");
            close(fd);
            continue;
        }
        pthread_t t;
        pthread_create(&t, NULL, serve, (void *)(long)fd);
        pthread_detach(t);
    }
}
