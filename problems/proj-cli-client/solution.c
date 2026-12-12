// Client dòng lệnh của project: ./cli <host> <cổng>. Luồng chính đọc lệnh từ stdin, luồng nhận khớp phản hồi theo request id.
#include <arpa/inet.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#define MAX_PENDING 16

static int g_fd;
static pthread_mutex_t g_mutex = PTHREAD_MUTEX_INITIALIZER;     // bảo vệ pending/closed
static pthread_cond_t g_cond = PTHREAD_COND_INITIALIZER;
static pthread_mutex_t g_out = PTHREAD_MUTEX_INITIALIZER;       // mỗi khối in ra liền nhau
static long pending_ids[MAX_PENDING];
static int pending = 0;
static bool closed = false;
static volatile bool quitting = false;

static int hexv(int c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static void unescape(char *s) {
    char *d = s;
    while (*s) {
        if (*s == '%' && hexv(s[1]) >= 0 && hexv(s[2]) >= 0) {
            *d++ = (char)(hexv(s[1]) * 16 + hexv(s[2]));
            s += 3;
        }
        else *d++ = *s++;
    }
    *d = '\0';
}

static bool read_line(char *buf, size_t size, char *carry, size_t *carry_len) {
    for (;;) {
        char *nl = memchr(carry, '\n', *carry_len);
        if (nl != NULL) {
            size_t n = (size_t)(nl - carry);
            if (n >= size) n = size - 1;
            memcpy(buf, carry, n);
            buf[n] = '\0';
            size_t used = (size_t)(nl - carry) + 1;
            memmove(carry, carry + used, *carry_len - used);
            *carry_len -= used;
            return true;
        }
        if (*carry_len >= 8000) *carry_len = 0;
        ssize_t r = recv(g_fd, carry + *carry_len, 8192 - *carry_len, 0);
        if (r <= 0) return false;
        *carry_len += (size_t)r;
    }
}

static int split(char *line, char *f[], int max) {
    int n = 0;
    char *p = line;
    for (;;) {
        f[n++] = p;
        char *bar = strchr(p, '|');
        if (bar == NULL || n == max) break;
        *bar = '\0';
        p = bar + 1;
    }
    for (int i = 0; i < n; i++) unescape(f[i]);
    return n;
}

static void release(long id) {
    pthread_mutex_lock(&g_mutex);
    for (int i = 0; i < pending; i++) {
        if (pending_ids[i] == id) {
            pending_ids[i] = pending_ids[--pending];
            break;
        }
    }
    pthread_cond_broadcast(&g_cond);
    pthread_mutex_unlock(&g_mutex);
}

static void *receiver(void *arg) {
    (void)arg;
    char carry[8192], line[8192];
    size_t carry_len = 0;
    while (read_line(line, sizeof(line), carry, &carry_len)) {
        char *f[64];
        int n = split(line, f, 64);
        pthread_mutex_lock(&g_out);
        if (strcmp(f[0], "PUSH") == 0) {
            printf("!");
            for (int i = 1; i < n; i++) printf(" %s", f[i]);
            printf("\n");
        }
        else if (strcmp(f[0], "RES") == 0 && n >= 4) {
            printf("%s %s", f[2], f[3]);
            for (int i = 4; i < n; i++) printf(" [%s]", f[i]);
            printf("\n");
            int rows = (strcmp(f[2], "101") == 0 && n >= 5) ? atoi(f[4]) : 0;
            for (int k = 0; k < rows; k++) {
                if (!read_line(line, sizeof(line), carry, &carry_len)) break;
                char *g[64];
                int m = split(line, g, 64);
                printf("  ");
                for (int i = 2; i < m; i++) printf(i > 2 ? " | %s" : "%s", g[i]);
                printf("\n");
            }
            fflush(stdout);
            pthread_mutex_unlock(&g_out);
            release(atol(f[1]));
            continue;
        }
        else {
            printf("? %s\n", f[0]);
        }
        fflush(stdout);
        pthread_mutex_unlock(&g_out);
    }
    if (!quitting) {
        pthread_mutex_lock(&g_out);
        printf("Server da dong ket noi\n");
        fflush(stdout);
        pthread_mutex_unlock(&g_out);
    }
    pthread_mutex_lock(&g_mutex);
    closed = true;
    pthread_cond_broadcast(&g_cond);
    pthread_mutex_unlock(&g_mutex);
    if (!quitting) exit(0);   // server đóng: thoát ngay dù luồng chính còn chờ stdin
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 3) return 1;
    g_fd = socket(AF_INET, SOCK_STREAM, 0);
    struct sockaddr_in a;
    memset(&a, 0, sizeof(a));
    a.sin_family = AF_INET;
    a.sin_port = htons((uint16_t)atoi(argv[2]));
    inet_pton(AF_INET, argv[1], &a.sin_addr);
    if (connect(g_fd, (struct sockaddr *)&a, sizeof(a)) != 0) {
        fprintf(stderr, "Khong ket noi duoc\n");
        return 1;
    }
    pthread_t t;
    pthread_create(&t, NULL, receiver, NULL);
    char line[4096];
    long next_id = 1;
    while (fgets(line, sizeof(line), stdin) != NULL) {
        line[strcspn(line, "\r\n")] = '\0';
        char out[8192];
        size_t len = 0;
        char *tok = strtok(line, " \t");
        if (tok == NULL) continue;
        pthread_mutex_lock(&g_mutex);
        while (pending >= MAX_PENDING && !closed) pthread_cond_wait(&g_cond, &g_mutex);
        bool stop = closed;
        if (!stop) pending_ids[pending++] = next_id;
        pthread_mutex_unlock(&g_mutex);
        if (stop) break;
        len += (size_t)snprintf(out + len, sizeof(out) - len, "%s|%ld", tok, next_id++);
        for (tok = strtok(NULL, " \t"); tok != NULL && len < sizeof(out) - 8; tok = strtok(NULL, " \t")) {
            out[len++] = '|';
            for (const unsigned char *p = (const unsigned char *)tok; *p && len < sizeof(out) - 8; p++) {
                if (*p == '%' || *p == '|' || *p < 0x20 || *p == 0x7F) len += (size_t)snprintf(out + len, 4, "%%%02X", *p);
                else out[len++] = (char)*p;
            }
        }
        out[len++] = '\n';
        if (send(g_fd, out, len, MSG_NOSIGNAL) < 0) break;
    }
    // hết stdin: chờ phản hồi còn lại tối đa 2 giây
    struct timespec ts;
    clock_gettime(CLOCK_REALTIME, &ts);
    ts.tv_sec += 2;
    pthread_mutex_lock(&g_mutex);
    while (pending > 0 && !closed) {
        if (pthread_cond_timedwait(&g_cond, &g_mutex, &ts) != 0) break;
    }
    pthread_mutex_unlock(&g_mutex);
    quitting = true;
    shutdown(g_fd, SHUT_RDWR);
    pthread_join(t, NULL);
    return 0;
}
