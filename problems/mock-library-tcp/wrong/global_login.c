// Sai có chủ đích: trạng thái đăng nhập lưu ở MỘT biến toàn cục thay vì trong từng Client
// (đăng nhập ở kết nối này làm kết nối khác cũng coi như đã đăng nhập).
#include <arpa/inet.h>
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <unistd.h>

#define MAX_CLIENTS 32
#define MAX_FD_CLIENTS 64
#define BUF_SIZE 4096
#define NBOOK 6
#define NREADER 32
#define LIMIT 3

typedef struct {
    int fd;
    int reader;  // 1..32, 0: chưa đăng nhập
    char buf[BUF_SIZE];
    size_t len;
} Client;

static Client cl[MAX_FD_CLIENTS];
static int nclients;
static int g_reader;  // SAI: dùng chung cho mọi kết nối

static const char *bid[NBOOK] = {"B01", "B02", "B03", "B04", "B05", "B06"};
static const char *btitle[NBOOK] = {"Lap_trinh_mang", "Mang_may_tinh", "He_dieu_hanh",
                                    "Co_so_du_lieu", "Lap_trinh_C", "Cau_truc_du_lieu"};
static int left[NBOOK] = {2, 1, 3, 1, 2, 1};
static int loans[NREADER + 1][LIMIT];  // chỉ số sách, theo thứ tự mượn
static int nloans[NREADER + 1];

static void reply(int fd, const char *s) {
    send(fd, s, strlen(s), 0);
    send(fd, "\n", 1, 0);
}

// sv01 .. sv32 -> 1..32; sai -> 0
static int parse_reader(const char *s) {
    if (strlen(s) != 4 || s[0] != 's' || s[1] != 'v') return 0;
    if (!isdigit((unsigned char)s[2]) || !isdigit((unsigned char)s[3])) return 0;
    int n = (s[2] - '0') * 10 + (s[3] - '0');
    return n >= 1 && n <= NREADER ? n : 0;
}

static int find_book(const char *id) {
    for (int i = 0; i < NBOOK; i++)
        if (strcmp(id, bid[i]) == 0) return i;
    return -1;
}

// chứa kw (không phân biệt hoa thường)?
static int contains_ci(const char *title, const char *kw) {
    size_t lt = strlen(title), lk = strlen(kw);
    for (size_t i = 0; i + lk <= lt; i++) {
        size_t j = 0;
        while (j < lk && tolower((unsigned char)title[i + j]) == tolower((unsigned char)kw[j])) j++;
        if (j == lk) return 1;
    }
    return 0;
}

static int loan_index(int r, int b) {
    for (int i = 0; i < nloans[r]; i++)
        if (loans[r][i] == b) return i;
    return -1;
}

// Trả về 0 nếu phải đóng client (QUIT).
static int handle(Client *c, char *line) {
    size_t n = strlen(line);
    if (n && line[n - 1] == '\r') line[--n] = 0;
    char *tok[3], *save = NULL;
    int nt = 0;
    for (char *t = strtok_r(line, " ", &save); t && nt < 3; t = strtok_r(NULL, " ", &save)) tok[nt++] = t;
    const char *cmd = nt ? tok[0] : "";
    char out[1024], row[128];

    if (nt == 2 && !strcmp(cmd, "LOGIN")) {
        int r = parse_reader(tok[1]);
        if (r) {
            g_reader = r;
            reply(c->fd, "200 OK");
        } else {
            reply(c->fd, "403 INVALID_ACCOUNT");
        }
    } else if (nt == 2 && !strcmp(cmd, "SEARCH")) {
        strcpy(out, "200 OK");
        int hits = 0;
        for (int i = 0; i < NBOOK; i++)
            if (contains_ci(btitle[i], tok[1])) {
                snprintf(row, sizeof row, "\n%s|%s|%d", bid[i], btitle[i], left[i]);
                strcat(out, row);
                hits++;
            }
        if (hits) {
            strcat(out, "\nEND");
            reply(c->fd, out);
        } else {
            reply(c->fd, "404 NOT_FOUND");
        }
    } else if (nt == 2 && (!strcmp(cmd, "BORROW") || !strcmp(cmd, "RETURN"))) {
        int b = find_book(tok[1]), r = g_reader;
        if (!r) {
            reply(c->fd, "401 NOT_LOGGED_IN");
        } else if (b < 0) {
            reply(c->fd, "404 BOOK_NOT_FOUND");
        } else if (!strcmp(cmd, "BORROW")) {
            if (loan_index(r, b) >= 0) {
                reply(c->fd, "409 ALREADY_BORROWED");
            } else if (nloans[r] >= LIMIT) {
                reply(c->fd, "403 LIMIT_EXCEEDED");
            } else if (left[b] == 0) {
                reply(c->fd, "409 NOT_AVAILABLE");
            } else {
                left[b]--;
                loans[r][nloans[r]++] = b;
                reply(c->fd, "200 OK");
            }
        } else {
            int k = loan_index(r, b);
            if (k < 0) {
                reply(c->fd, "409 NOT_BORROWED");
            } else {
                for (int i = k; i + 1 < nloans[r]; i++) loans[r][i] = loans[r][i + 1];  // giữ thứ tự mượn
                nloans[r]--;
                left[b]++;
                reply(c->fd, "200 OK");
            }
        }
    } else if (nt == 1 && !strcmp(cmd, "MYBOOKS")) {
        if (!g_reader) {
            reply(c->fd, "401 NOT_LOGGED_IN");
        } else {
            strcpy(out, "200 OK");
            for (int i = 0; i < nloans[g_reader]; i++) {
                int b = loans[g_reader][i];
                snprintf(row, sizeof row, "\n%s|%s", bid[b], btitle[b]);
                strcat(out, row);
            }
            strcat(out, "\nEND");
            reply(c->fd, out);
        }
    } else if (nt == 1 && !strcmp(cmd, "QUIT")) {
        reply(c->fd, "200 OK");
        return 0;
    } else {
        reply(c->fd, "400 BAD_REQUEST");
    }
    return 1;
}

static void drop(Client *c) {
    close(c->fd);
    c->fd = -1;
    nclients--;
}

int main(int argc, char *argv[]) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s <port>\n", argv[0]);
        return 1;
    }
    for (int i = 0; i < MAX_FD_CLIENTS; i++) cl[i].fd = -1;
    int ls = socket(AF_INET, SOCK_STREAM, 0);
    int yes = 1;
    setsockopt(ls, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes);
    struct sockaddr_in addr = {0};
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_ANY);
    addr.sin_port = htons(atoi(argv[1]));
    if (bind(ls, (struct sockaddr *)&addr, sizeof addr) < 0 || listen(ls, 64) < 0) {
        perror("bind/listen");
        return 1;
    }
    for (;;) {
        fd_set rd;
        FD_ZERO(&rd);
        FD_SET(ls, &rd);
        int maxfd = ls;
        for (int i = 0; i < MAX_FD_CLIENTS; i++)
            if (cl[i].fd >= 0) {
                FD_SET(cl[i].fd, &rd);
                if (cl[i].fd > maxfd) maxfd = cl[i].fd;
            }
        if (select(maxfd + 1, &rd, NULL, NULL, NULL) < 0) continue;
        if (FD_ISSET(ls, &rd)) {
            int fd = accept(ls, NULL, NULL);
            if (fd >= 0 && nclients >= MAX_CLIENTS) {
                reply(fd, "503 SERVER_BUSY");
                close(fd);
            } else if (fd >= 0) {
                for (int i = 0; i < MAX_FD_CLIENTS; i++)
                    if (cl[i].fd < 0) {
                        cl[i].fd = fd;
                        cl[i].len = 0;
                        g_reader = 0;
                        nclients++;
                        reply(fd, "200 OK");
                        break;
                    }
            }
        }
        for (int i = 0; i < MAX_FD_CLIENTS; i++) {
            Client *c = &cl[i];
            if (c->fd < 0 || !FD_ISSET(c->fd, &rd)) continue;
            ssize_t k = recv(c->fd, c->buf + c->len, BUF_SIZE - 1 - c->len, 0);
            if (k <= 0) {
                drop(c);
                continue;
            }
            c->len += (size_t)k;
            c->buf[c->len] = 0;
            char *start = c->buf, *nl;
            int alive = 1;
            while (alive && (nl = strchr(start, '\n'))) {
                *nl = 0;
                alive = handle(c, start);
                start = nl + 1;
            }
            if (!alive) {
                drop(c);
                continue;
            }
            c->len -= (size_t)(start - c->buf);
            memmove(c->buf, start, c->len);
            if (c->len == BUF_SIZE - 1) c->len = 0;
        }
    }
}
