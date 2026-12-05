// Thư viện nhỏ dùng chung cho harness của nhóm bài luyện đọc ghi (chỉ chạy trong bộ chấm, không phải của người làm).
// Mọi hàm đều tự mở/đóng tệp bằng stdio để không dùng chung trạng thái với bài nộp.
#ifndef IOLIB_H
#define IOLIB_H

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static int io_hexval(int c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    return -1;
}

// Giải mã chuỗi hex; "-" là rỗng. Trả về số byte (out phải đủ strlen(h)/2 byte).
static size_t io_unhex(const char *h, unsigned char *out) {
    if (h[0] == '-' && (h[1] == 0 || h[1] == '\n')) return 0;
    size_t n = 0;
    while (io_hexval(h[0]) >= 0 && io_hexval(h[1]) >= 0) {
        out[n++] = (unsigned char)(io_hexval(h[0]) * 16 + io_hexval(h[1]));
        h += 2;
    }
    return n;
}

static void io_show(const unsigned char *s, size_t n) {
    for (size_t i = 0; i < n; i++) {
        unsigned char c = s[i];
        if (c == '\n') fputs("\\n", stdout);
        else if (c == '\r') fputs("\\r", stdout);
        else if (c == 0) fputs("\\0", stdout);
        else if (c < 32 || c > 126) printf("\\x%02x", c);
        else putchar(c);
    }
}

static int io_write_file(const char *name, const unsigned char *d, size_t n, const char *mode) {
    FILE *f = fopen(name, mode);
    if (!f) return -1;
    if (n) fwrite(d, 1, n, f);
    fclose(f);
    return 0;
}

static int io_exists(const char *name) {
    struct stat st;
    return stat(name, &st) == 0;
}

// Đọc cả tệp vào bộ nhớ cấp phát; trả NULL nếu không mở được.
static unsigned char *io_slurp(const char *name, size_t *n) {
    FILE *f = fopen(name, "rb");
    if (!f) return NULL;
    size_t cap = 4096, len = 0;
    unsigned char *b = malloc(cap);
    size_t k;
    while ((k = fread(b + len, 1, cap - len, f)) > 0) {
        len += k;
        if (len == cap) {
            cap *= 2;
            b = realloc(b, cap);
        }
    }
    fclose(f);
    *n = len;
    return b;
}

static void io_cat(const char *name) {
    size_t n;
    unsigned char *b = io_slurp(name, &n);
    if (!b) {
        printf("FILE %s MISSING\n", name);
        return;
    }
    printf("FILE %s %zu: ", name, n);
    io_show(b, n);
    putchar('\n');
    free(b);
}

static unsigned long long io_fnv(const unsigned char *b, size_t n) {
    unsigned long long h = 1469598103934665603ULL;
    for (size_t i = 0; i < n; i++) {
        h ^= b[i];
        h *= 1099511628211ULL;
    }
    return h;
}

static void io_hash(const char *name) {
    size_t n;
    unsigned char *b = io_slurp(name, &n);
    if (!b) {
        printf("FILE %s MISSING\n", name);
        return;
    }
    printf("FILE %s %zu hash=%016llx\n", name, n, io_fnv(b, n));
    free(b);
}

static void io_mode(const char *name) {
    struct stat st;
    if (stat(name, &st) != 0) printf("MODE %s MISSING\n", name);
    else printf("MODE %s %03o\n", name, (unsigned)(st.st_mode & 0777));
}

// n byte giả ngẫu nhiên tái lập được từ seed.
static void io_gen(unsigned char *out, size_t n, unsigned seed) {
    unsigned x = seed;
    for (size_t i = 0; i < n; i++) {
        x = x * 1103515245u + 12345u;
        out[i] = (unsigned char)((x >> 16) & 0xff);
    }
}

static int io_gen_file(const char *name, size_t n, unsigned seed) {
    unsigned char *b = malloc(n ? n : 1);
    io_gen(b, n, seed);
    int r = io_write_file(name, b, n, "wb");
    free(b);
    return r;
}

#endif
