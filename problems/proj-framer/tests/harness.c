// Harness của bộ chấm cho bài proj-framer: đọc kịch bản từ stdin, mỗi dòng một lệnh (dữ liệu viết bằng hex, "." = rỗng).
//   INIT <0|1>               framer_init(strip_cr)
//   FEED <hex>               framer_feed một lần, in mã trả về và framer_free_size
//   FEEDN <hex1byte> <n>     framer_feed n byte giống nhau
//   DRAIN                    gọi framer_next_line đến khi NEED_MORE_DATA, in từng sự kiện
//   BYTES <hex>              mỗi byte: feed 1 byte rồi DRAIN (in sự kiện), cuối cùng in NEED
//   CHUNKS <seed> <max> <hex> feed theo mảnh ngẫu nhiên 1..max (không vượt chỗ trống), DRAIN sau mỗi mảnh
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "framer.h"
#include "size_limits.h"

// Các byte ngay trước bộ đệm là CR: đọc lùi trước đầu bộ đệm (dòng rỗng + strip_cr) sẽ thấy CR giả và làm sai kết quả.
static struct {
    char pad[16];
    framer_t fr;
} box;
#define fr (box.fr)

static int hexval(int c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    return -1;
}

static size_t unhex(const char *h, unsigned char *out) {
    if (h[0] == '.' && h[1] == '\0') return 0;
    size_t n = 0;
    for (; h[0] != '\0' && h[1] != '\0'; h += 2) out[n++] = (unsigned char)(hexval(h[0]) * 16 + hexval(h[1]));
    return n;
}

static unsigned long long fnv(const unsigned char *b, size_t n) {
    unsigned long long h = 1469598103934665603ULL;
    for (size_t i = 0; i < n; i++) {
        h ^= b[i];
        h *= 1099511628211ULL;
    }
    return h;
}

static void show(const unsigned char *s, size_t n) {
    for (size_t i = 0; i < n; i++) {
        unsigned char c = s[i];
        if (c == '\n') fputs("\\n", stdout);
        else if (c == '\r') fputs("\\r", stdout);
        else if (c == 0) fputs("\\0", stdout);
        else if (c < 32 || c > 126) printf("\\x%02x", c);
        else putchar(c);
    }
}

// In sự kiện cho tới khi NEED_MORE_DATA. `final` = in dòng NEED cuối.
static void drain(int final) {
    static unsigned char line[MAX_LINE_SIZE + 16];
    for (int guard = 0; guard < 100000; guard++) {
        memset(line, 0xAA, sizeof line);
        size_t len = 999999;
        framer_result_t r = framer_next_line(&fr, (char *)line, MAX_LINE_SIZE, &len);
        if (r == FRAMER_NEED_MORE_DATA) {
            if (final) printf("NEED free=%zu\n", framer_free_size(&fr));
            return;
        }
        if (r == FRAMER_LINE_TOO_LONG) {
            puts("TOOLONG");
            continue;
        }
        if (r != FRAMER_LINE_READY || len >= MAX_LINE_SIZE) {
            puts("BADRESULT");
            return;
        }
        printf("LINE len=%zu hash=%016llx head=", len, fnv(line, len));
        show(line, len < 24 ? len : 24);
        if (line[len] != '\0') fputs(" NOTERMINATOR", stdout);
        for (size_t i = MAX_LINE_SIZE; i < sizeof line; i++)
            if (line[i] != 0xAA) {
                fputs(" OVERFLOW", stdout);
                break;
            }
        putchar('\n');
    }
    puts("LOOP");
}

int main(void) {
    static char cmd[1 << 18];
    static unsigned char data[1 << 17];
    memset(box.pad, '\r', sizeof box.pad);
    framer_init(&fr, 0);
    while (fgets(cmd, sizeof cmd, stdin) != NULL) {
        char *toks[8];
        size_t nt = 0;
        for (char *t = strtok(cmd, " \r\n"); t != NULL && nt < 8; t = strtok(NULL, " \r\n")) toks[nt++] = t;
        if (nt == 0) continue;
        if (strcmp(toks[0], "INIT") == 0 && nt == 2) {
            framer_init(&fr, atoi(toks[1]) != 0);
        }
        else if (strcmp(toks[0], "FEED") == 0 && nt == 2) {
            size_t n = unhex(toks[1], data);
            status_t st = framer_feed(&fr, (const char *)data, n);
            printf("FEED %d free=%zu\n", (int)st, framer_free_size(&fr));
        }
        else if (strcmp(toks[0], "FEEDN") == 0 && nt == 3) {
            unsigned char b = (unsigned char)(hexval(toks[1][0]) * 16 + hexval(toks[1][1]));
            size_t n = (size_t)atol(toks[2]);
            memset(data, b, n);
            status_t st = framer_feed(&fr, (const char *)data, n);
            printf("FEED %d free=%zu\n", (int)st, framer_free_size(&fr));
        }
        else if (strcmp(toks[0], "DRAIN") == 0) {
            drain(1);
        }
        else if (strcmp(toks[0], "BYTES") == 0 && nt == 2) {
            size_t n = unhex(toks[1], data);
            for (size_t i = 0; i < n; i++) {
                if (framer_feed(&fr, (const char *)data + i, 1) != STATUS_OK) {
                    puts("FEEDFAIL");
                    break;
                }
                drain(0);
            }
            printf("NEED free=%zu\n", framer_free_size(&fr));
        }
        else if (strcmp(toks[0], "CHUNKS") == 0 && nt == 4) {
            unsigned seed = (unsigned)atol(toks[1]);
            size_t maxc = (size_t)atol(toks[2]);
            size_t n = unhex(toks[3], data);
            for (size_t i = 0; i < n;) {
                seed = seed * 1103515245u + 12345u;
                size_t want = 1 + (seed >> 16) % maxc;
                size_t room = framer_free_size(&fr);
                if (want > room) want = room;
                if (want > n - i) want = n - i;
                if (want == 0 || framer_feed(&fr, (const char *)data + i, want) != STATUS_OK) {
                    puts("FEEDFAIL");
                    break;
                }
                i += want;
                drain(0);
            }
            printf("NEED free=%zu\n", framer_free_size(&fr));
        }
    }
    return 0;
}
