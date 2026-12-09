// Sai có chủ đích: mỗi client một luồng nhưng KHÔNG khoá mutex quanh "kiểm tra vị trí trống rồi chiếm"
// và "kiểm tra tài khoản chưa dùng rồi đăng nhập" (race condition). usleep chỉ làm lỗi lộ ra ổn định.
#include <arpa/inet.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define MAX_CLIENTS 32
#define NSLOTS 20
#define NUSERS 32

static int online[NUSERS];
static int owner[NSLOTS + 1];
static int nclients;
static pthread_mutex_t count_lock = PTHREAD_MUTEX_INITIALIZER;

static void reply(int fd, const char *s) {
    send(fd, s, strlen(s), 0);
    send(fd, "\n", 1, 0);
}

static int find_user(const char *s) {
    if (strlen(s) != 6 || strncmp(s, "user", 4) != 0) return -1;
    if (s[4] < '0' || s[4] > '9' || s[5] < '0' || s[5] > '9') return -1;
    int n = (s[4] - '0') * 10 + (s[5] - '0');
    return (n >= 1 && n <= NUSERS) ? n - 1 : -1;
}

static int parse_slot(const char *s) {
    size_t len = strlen(s);
    if (len < 1 || len > 3) return 0;
    int v = 0;
    for (size_t i = 0; i < len; i++) {
        if (s[i] < '0' || s[i] > '9') return 0;
        v = v * 10 + (s[i] - '0');
    }
    return (v >= 1 && v <= NSLOTS) ? v : 0;
}

static void *serve(void *arg) {
    int fd = (int)(long)arg, user = -1, slot = 0;
    char buf[4096];
    size_t len = 0;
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
            if (nt == 3 && !strcmp(cmd, "LOGIN")) {
                int u = find_user(tok[1]);
                if (u < 0 || strcmp(tok[2], "123456")) reply(fd, "401 UNAUTHORIZED BAD_CREDENTIALS");
                else if (user >= 0) reply(fd, "409 CONFLICT ALREADY_LOGGED_IN");
                else if (online[u]) reply(fd, "409 CONFLICT ACCOUNT_IN_USE");
                else {
                    usleep(2000);  // luồng khác chen vào giữa kiểm tra và ghi
                    online[u] = 1;
                    user = u;
                    reply(fd, "200 OK");
                }
            } else if (nt == 1 && !strcmp(cmd, "LIST")) {
                if (user < 0) reply(fd, "401 UNAUTHORIZED NOT_LOGGED_IN");
                else {
                    int l = snprintf(out, sizeof out, "200 OK ");
                    for (int s = 1; s <= NSLOTS; s++)
                        l += snprintf(out + l, sizeof out - l, "%s%d:%s", s > 1 ? "," : "", s,
                                      owner[s] >= 0 ? "OCCUPIED" : "FREE");
                    reply(fd, out);
                }
            } else if (nt == 1 && !strcmp(cmd, "MY_SLOT")) {
                if (user < 0) reply(fd, "401 UNAUTHORIZED NOT_LOGGED_IN");
                else if (slot) {
                    snprintf(out, sizeof out, "200 OK %d", slot);
                    reply(fd, out);
                } else reply(fd, "200 OK NONE");
            } else if (nt == 2 && !strcmp(cmd, "PARK")) {
                int s = parse_slot(tok[1]);
                if (!s) reply(fd, "400 BAD_REQUEST");
                else if (user < 0) reply(fd, "401 UNAUTHORIZED NOT_LOGGED_IN");
                else if (slot) reply(fd, "409 CONFLICT ALREADY_PARKED");
                else if (owner[s] >= 0) reply(fd, "409 CONFLICT SLOT_OCCUPIED");
                else {
                    usleep(2000);  // luồng khác chen vào giữa kiểm tra và ghi
                    owner[s] = user;
                    slot = s;
                    snprintf(out, sizeof out, "200 OK %d", s);
                    reply(fd, out);
                }
            } else if (nt == 2 && !strcmp(cmd, "LEAVE")) {
                int s = parse_slot(tok[1]);
                if (!s) reply(fd, "400 BAD_REQUEST");
                else if (user < 0) reply(fd, "401 UNAUTHORIZED NOT_LOGGED_IN");
                else if (owner[s] < 0) reply(fd, "409 CONFLICT SLOT_FREE");
                else if (owner[s] != user) reply(fd, "409 CONFLICT NOT_YOUR_SLOT");
                else {
                    owner[s] = -1;
                    slot = 0;
                    snprintf(out, sizeof out, "200 OK %d", s);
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
    if (user >= 0) online[user] = 0;
    if (slot) owner[slot] = -1;
    close(fd);
    pthread_mutex_lock(&count_lock);
    nclients--;
    pthread_mutex_unlock(&count_lock);
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 2) return 1;
    for (int s = 0; s <= NSLOTS; s++) owner[s] = -1;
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
            reply(fd, "500 SERVER_ERROR SERVER_BUSY");
            close(fd);
            continue;
        }
        pthread_t t;
        pthread_create(&t, NULL, serve, (void *)(long)fd);
        pthread_detach(t);
    }
}
