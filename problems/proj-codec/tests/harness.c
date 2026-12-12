// Harness của bộ chấm cho bài proj-codec: đọc kịch bản từ stdin, mỗi dòng một lệnh, dữ liệu viết bằng hex ("." = rỗng).
//   SPLIT <max> <hex>            codec_split trên dòng <hex> với tối đa <max> trường
//   ESC <outsize> <hex>          codec_escape vào bộ đệm <outsize> byte
//   JOIN <outsize> <hex>...      codec_join các trường (mỗi trường một chuỗi hex)
//   ROUND <hex>...               codec_join (bộ đệm 8192), bỏ LF cuối, codec_split lại
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "codec.h"
#include "size_limits.h"

static int hexval(int c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    return -1;
}

// "." hoặc chuỗi hex -> byte; trả độ dài.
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

static void print_hex(const unsigned char *b, size_t n) {
    if (n == 0) {
        putchar('.');
        return;
    }
    for (size_t i = 0; i < n; i++) printf("%02x", b[i]);
}

static void show(const unsigned char *s, size_t n) {
    for (size_t i = 0; i < n; i++) {
        unsigned char c = s[i];
        if (c == '\n') fputs("\\n", stdout);
        else if (c < 32 || c > 126) printf("\\x%02x", c);
        else putchar(c);
    }
}

static void print_fields(char *const fields[], size_t count) {
    printf(" n=%zu", count);
    for (size_t i = 0; i < count; i++) {
        putchar(i == 0 ? ' ' : ',');
        print_hex((const unsigned char *)fields[i], strlen(fields[i]));
    }
}

static int canary_ok(const unsigned char *buf, size_t from, size_t count) {
    for (size_t i = from; i < from + count; i++)
        if (buf[i] != 0xAA) return 0;
    return 1;
}

static void do_split(size_t max, const char *hex) {
    static unsigned char raw[1 << 16];
    size_t n = unhex(hex, raw);
    unsigned char *line = malloc(n + 1 + 16);
    memset(line, 0xAA, n + 1 + 16);
    memcpy(line, raw, n);
    line[n] = '\0';
    char **fields = calloc(max + 8, sizeof(char *));
    for (size_t i = max; i < max + 8; i++) fields[i] = (char *)(size_t)0x1;
    size_t count = 12345;
    status_t st = codec_split((char *)line, fields, max, &count);
    printf("SPLIT %d", (int)st);
    if (st == STATUS_OK) print_fields(fields, count);
    int bad = !canary_ok(line, n + 1, 16);
    for (size_t i = max; i < max + 8; i++) bad |= fields[i] != (char *)(size_t)0x1;
    if (bad) printf(" OVERFLOW");
    putchar('\n');
    free(fields);
    free(line);
}

static void do_escape(size_t outsize, const char *hex) {
    static unsigned char raw[1 << 16];
    size_t n = unhex(hex, raw);
    raw[n] = '\0';
    unsigned char *out = malloc(outsize + 16);
    memset(out, 0xAA, outsize + 16);
    status_t st = codec_escape((const char *)raw, (char *)out, outsize);
    printf("ESC %d", (int)st);
    if (st == STATUS_OK) {
        size_t len = strlen((char *)out);
        putchar(' ');
        print_hex(out, len);
    }
    if (!canary_ok(out, outsize, 16)) printf(" OVERFLOW");
    putchar('\n');
    free(out);
}

static void join_and_print(const char *tag, size_t outsize, char **fields, size_t count, unsigned char **result, size_t *result_len) {
    unsigned char *out = malloc(outsize + 16);
    memset(out, 0xAA, outsize + 16);
    size_t out_len = 777777;
    status_t st = codec_join((const char *const *)fields, count, (char *)out, outsize, &out_len);
    printf("%s %d", tag, (int)st);
    if (st == STATUS_OK) {
        printf(" len=%zu hash=%016llx", out_len, fnv(out, out_len));
        if (out_len <= 80) {
            fputs(" text=", stdout);
            show(out, out_len);
        }
        if (strlen((char *)out) != out_len || out[out_len - 1] != '\n') fputs(" BADEND", stdout);
    }
    if (!canary_ok(out, outsize, 16)) printf(" OVERFLOW");
    if (result != NULL && st == STATUS_OK) {
        *result = out;
        *result_len = out_len;
    }
    else {
        free(out);
    }
    if (result == NULL || st != STATUS_OK) putchar('\n');
}

static char **parse_fields(char *toks[], size_t count) {
    static unsigned char pool[1 << 16];
    static char *fields[256];
    size_t used = 0;
    for (size_t i = 0; i < count; i++) {
        size_t n = unhex(toks[i], pool + used);
        pool[used + n] = '\0';
        fields[i] = (char *)(pool + used);
        used += n + 1;
    }
    return fields;
}

int main(void) {
    static char line[1 << 17];
    while (fgets(line, sizeof line, stdin) != NULL) {
        char *toks[300];
        size_t nt = 0;
        for (char *t = strtok(line, " \r\n"); t != NULL && nt < 300; t = strtok(NULL, " \r\n")) toks[nt++] = t;
        if (nt == 0) continue;
        if (strcmp(toks[0], "SPLIT") == 0 && nt == 3) {
            do_split((size_t)atol(toks[1]), toks[2]);
        }
        else if (strcmp(toks[0], "ESC") == 0 && nt == 3) {
            do_escape((size_t)atol(toks[1]), toks[2]);
        }
        else if (strcmp(toks[0], "JOIN") == 0 && nt >= 2) {
            char **fields = parse_fields(toks + 2, nt - 2);
            join_and_print("JOIN", (size_t)atol(toks[1]), fields, nt - 2, NULL, NULL);
        }
        else if (strcmp(toks[0], "ROUND") == 0) {
            char **fields = parse_fields(toks + 1, nt - 1);
            unsigned char *joined = NULL;
            size_t joined_len = 0;
            join_and_print("ROUND", 8192, fields, nt - 1, &joined, &joined_len);
            if (joined != NULL) {
                joined[joined_len - 1] = '\0';   // bỏ LF cuối
                char *back[MAX_FIELD_COUNT + 8];
                size_t count = 0;
                status_t st = codec_split((char *)joined, back, MAX_FIELD_COUNT, &count);
                printf(" split=%d", (int)st);
                if (st == STATUS_OK) print_fields(back, count);
                putchar('\n');
                free(joined);
            }
        }
    }
    return 0;
}
