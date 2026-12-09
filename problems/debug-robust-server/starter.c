#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>

#define MAX_BLOB 65536
#define MAX_NAMES 100
#define BUF_SIZE (MAX_BLOB + 4096)

struct entry {
    char name[33];
    unsigned char *data;
    int len;
};
static struct entry store[MAX_NAMES];
static int nstore = 0;

static struct entry *find(const char *name) {
    for (int i = 0; i < nstore; i++)
        if (strcmp(store[i].name, name) == 0) return &store[i];
    return NULL;
}

static int valid_name(const char *s) {
    int len = (int)strlen(s);
    if (len < 1 || len > 32) return 0;
    for (int i = 0; i < len; i++) {
        char c = s[i];
        int ok = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '.' || c == '_' ||
                 c == '-';
        if (!ok) return 0;
    }
    return 1;
}

static int parse_len(const char *s) {
    int len = (int)strlen(s);
    if (len < 1 || len > 6) return -1;
    int v = 0;
    for (int i = 0; i < len; i++) {
        if (s[i] < '0' || s[i] > '9') return -1;
        v = v * 10 + (s[i] - '0');
    }
    return v >= MAX_BLOB ? -1 : v;
}

static void reply(int client, const char *s) { send(client, s, strlen(s), 0); }

static unsigned char buf[BUF_SIZE];
static int buflen;

static int fill(int client) {
    if (buflen == BUF_SIZE) return 0;
    int n = recv(client, buf + buflen, BUF_SIZE - buflen, 0);
    if (n <= 0) return 0;
    buflen += n;
    return 1;
}

static void consume(int count) {
    memmove(buf, buf + count, buflen - count);
    buflen -= count;
}

void serve(int client) {
    for (;;) {
        unsigned char *nl;
        while ((nl = memchr(buf, '\n', buflen)) == NULL) {
            if (!fill(client)) return;
        }
        int linelen = (int)(nl - buf);
        char line[BUF_SIZE > 1024 ? 1024 : BUF_SIZE];
        int copy = linelen < (int)sizeof(line) - 1 ? linelen : (int)sizeof(line) - 1;
        memcpy(line, buf, copy);
        line[copy] = 0;
        consume(linelen + 1);
        int l = (int)strlen(line);
        if (l > 0 && line[l - 1] == '\r') line[l - 1] = 0;

        char *tok[5];
        int nt = 0;
        char *p = line;
        for (;;) {
            if (nt < 5) tok[nt] = p;
            nt++;
            char *sp = strchr(p, ' ');
            if (!sp) break;
            *sp = 0;
            p = sp + 1;
        }

        if (strcmp(tok[0], "PUT") == 0) {
            int n = -1;
            if (nt == 3 && valid_name(tok[1])) n = parse_len(tok[2]);
            if (n < 0) {
                reply(client, "400 BAD_REQUEST\n");
                return;
            }
            while (buflen < n)
                if (!fill(client)) return;
            struct entry *e = find(tok[1]);
            if (!e && nstore == MAX_NAMES) {
                reply(client, "409 STORAGE_FULL\n");
                continue;
            }
            unsigned char *copyd = malloc(n > 0 ? n : 1);
            strncpy((char *)copyd, (char *)buf, n);
            consume(n);
            if (!e) {
                e = &store[nstore++];
                strcpy(e->name, tok[1]);
                e->data = NULL;
            }
            free(e->data);
            e->data = copyd;
            e->len = n;
            reply(client, "200 OK\n");
        } else if (strcmp(tok[0], "GET") == 0 && nt == 2 && valid_name(tok[1])) {
            struct entry *e = find(tok[1]);
            if (!e) {
                reply(client, "404 NOT_FOUND\n");
            } else {
                char head[32];
                int h = sprintf(head, "200 %d\n", e->len);
                send(client, head, h, 0);
                if (e->len > 0) send(client, e->data, e->len, 0);
            }
        } else if (strcmp(tok[0], "QUIT") == 0 && nt == 1) {
            reply(client, "200 BYE\n");
            return;
        } else {
            reply(client, "400 BAD_REQUEST\n");
        }
    }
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
    if (listen(listener, 5) == -1) {
        perror("listen() failed");
        return 1;
    }
    for (;;) {
        int client = accept(listener, NULL, NULL);
        if (client == -1) continue;
        serve(client);
    }
}
