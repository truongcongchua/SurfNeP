// Sai có chủ đích: mỗi client một luồng, mỗi tài khoản một mutex, nhưng khoá "tài khoản mình trước, tài khoản
// nhận sau". Hai người chuyển ngược chiều nhau cùng lúc thì mỗi luồng giữ một khoá và chờ khoá kia: DEADLOCK.
// (Bản đúng: luôn khoá theo thứ tự chỉ số tài khoản tăng dần, hoặc dùng một mutex chung.)
#include <arpa/inet.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define MAX_CLIENTS 32
#define NACC 5
#define HMAX 10

typedef struct {
    const char *no, *pin;
    long balance;
    char hist[HMAX][48];
    int head, count;
    pthread_mutex_t lock;
} Account;

static Account acc[NACC] = {
    {"1001", "1111", 5000000, {{0}}, 0, 0, PTHREAD_MUTEX_INITIALIZER},
    {"1002", "2222", 3000000, {{0}}, 0, 0, PTHREAD_MUTEX_INITIALIZER},
    {"1003", "3333", 1000000, {{0}}, 0, 0, PTHREAD_MUTEX_INITIALIZER},
    {"1004", "4444", 0, {{0}}, 0, 0, PTHREAD_MUTEX_INITIALIZER},
    {"1005", "5555", 200000, {{0}}, 0, 0, PTHREAD_MUTEX_INITIALIZER},
};
static int nclients;
static pthread_mutex_t count_lock = PTHREAD_MUTEX_INITIALIZER;

static void reply(int fd, const char *s) {
    send(fd, s, strlen(s), 0);
    send(fd, "\n", 1, 0);
}

static int find_acc(const char *no) {
    for (int i = 0; i < NACC; i++)
        if (strcmp(no, acc[i].no) == 0) return i;
    return -1;
}

static long parse_amount(const char *s) {
    size_t len = strlen(s);
    if (len < 1 || len > 9) return 0;
    long v = 0;
    for (size_t i = 0; i < len; i++) {
        if (s[i] < '0' || s[i] > '9') return 0;
        v = v * 10 + (s[i] - '0');
    }
    return v;
}

static void add_hist(Account *a, const char *dir, const char *other, long amount) {
    snprintf(a->hist[a->head], sizeof a->hist[0], "%s|%s|%ld", dir, other, amount);
    a->head = (a->head + 1) % HMAX;
    if (a->count < HMAX) a->count++;
}

static int handle(int fd, int *me, char *line) {
    size_t n = strlen(line);
    if (n && line[n - 1] == '\r') line[--n] = 0;
    char *tok[4], *save = NULL, out[1024];
    int nt = 0;
    for (char *t = strtok_r(line, " ", &save); t && nt < 4; t = strtok_r(NULL, " ", &save)) tok[nt++] = t;
    const char *cmd = nt ? tok[0] : "";
    if (nt == 3 && !strcmp(cmd, "LOGIN")) {
        int i = find_acc(tok[1]);
        if (i >= 0 && !strcmp(acc[i].pin, tok[2])) {
            *me = i;
            reply(fd, "200 OK");
        } else reply(fd, "403 INVALID_ACCOUNT");
    } else if (nt == 1 && !strcmp(cmd, "BALANCE")) {
        if (*me < 0) reply(fd, "401 NOT_LOGGED_IN");
        else {
            pthread_mutex_lock(&acc[*me].lock);
            snprintf(out, sizeof out, "200 OK %ld", acc[*me].balance);
            pthread_mutex_unlock(&acc[*me].lock);
            reply(fd, out);
        }
    } else if (nt == 3 && !strcmp(cmd, "TRANSFER")) {
        long amount = parse_amount(tok[2]);
        int to = find_acc(tok[1]);
        if (amount == 0) reply(fd, "400 BAD_REQUEST");
        else if (*me < 0) reply(fd, "401 NOT_LOGGED_IN");
        else if (to < 0) reply(fd, "404 ACCOUNT_NOT_FOUND");
        else if (to == *me) reply(fd, "409 SAME_ACCOUNT");
        else {
            Account *from = &acc[*me], *dst = &acc[to];
            pthread_mutex_lock(&from->lock);  // SAI: thứ tự khoá phụ thuộc chiều chuyển
            usleep(1000);
            pthread_mutex_lock(&dst->lock);
            if (amount > from->balance) {
                snprintf(out, sizeof out, "409 INSUFFICIENT_FUNDS");
            } else {
                from->balance -= amount;
                dst->balance += amount;
                add_hist(from, "OUT", dst->no, amount);
                add_hist(dst, "IN", from->no, amount);
                snprintf(out, sizeof out, "200 OK %ld", from->balance);
            }
            pthread_mutex_unlock(&dst->lock);
            pthread_mutex_unlock(&from->lock);
            reply(fd, out);
        }
    } else if (nt == 1 && !strcmp(cmd, "HISTORY")) {
        if (*me < 0) reply(fd, "401 NOT_LOGGED_IN");
        else {
            Account *a = &acc[*me];
            pthread_mutex_lock(&a->lock);
            int len = snprintf(out, sizeof out, "200 OK %d", a->count);
            for (int i = 0; i < a->count; i++)
                len += snprintf(out + len, sizeof out - len, "\n%s", a->hist[(a->head - 1 - i + HMAX) % HMAX]);
            pthread_mutex_unlock(&a->lock);
            reply(fd, out);
        }
    } else if (nt == 1 && !strcmp(cmd, "QUIT")) {
        reply(fd, "200 OK");
        return 0;
    } else reply(fd, "400 BAD_REQUEST");
    return 1;
}

static void *serve(void *arg) {
    int fd = (int)(long)arg, me = -1, alive = 1;
    char buf[4096];
    size_t len = 0;
    reply(fd, "200 OK");
    while (alive) {
        ssize_t k = recv(fd, buf + len, sizeof buf - 1 - len, 0);
        if (k <= 0) break;
        len += (size_t)k;
        buf[len] = 0;
        char *start = buf, *nl;
        while (alive && (nl = strchr(start, '\n'))) {
            *nl = 0;
            alive = handle(fd, &me, start);
            start = nl + 1;
        }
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
