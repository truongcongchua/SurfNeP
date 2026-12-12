// Harness của bộ chấm cho bài proj-log-redact: đọc kịch bản từ stdin, mỗi dòng một lệnh, dữ liệu viết bằng hex ("." = rỗng).
//   RED <outsize> <0|1> <lệnh> <dòng>   log_redact(lệnh, is_response, dòng) vào bộ đệm <outsize> byte
//   CMD <outsize> <dòng>                log_extract_command
//   PIPE <yêu cầu> [<phản hồi>]         như log_message: lấy tên lệnh (bộ đệm COMMAND_NAME_SIZE) từ dòng yêu cầu,
//                                       che yêu cầu rồi che phản hồi (nếu có) bằng đúng tên lệnh đó
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "log.h"
#include "size_limits.h"

static int hexval(int c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    return -1;
}

static void unhex(const char *h, char *out) {
    size_t n = 0;
    if (!(h[0] == '.' && h[1] == '\0')) {
        for (; h[0] != '\0' && h[1] != '\0'; h += 2) out[n++] = (char)(hexval(h[0]) * 16 + hexval(h[1]));
    }
    out[n] = '\0';
}

static void show(const char *s) {
    for (; *s != '\0'; s++) {
        unsigned char c = (unsigned char)*s;
        if (c == '\n') fputs("\\n", stdout);
        else if (c == '\r') fputs("\\r", stdout);
        else if (c < 32 || c > 126) printf("\\x%02x", c);
        else putchar(c);
    }
}

static int canary_ok(const unsigned char *buf, size_t from) {
    for (size_t i = from; i < from + 16; i++)
        if (buf[i] != 0xAA) return 0;
    return 1;
}

static void redact_and_print(const char *tag, const char *cmd, bool resp, const char *line, size_t outsize) {
    unsigned char *out = malloc(outsize + 16);
    memset(out, 0xAA, outsize + 16);
    log_redact(cmd, resp, line, (char *)out, outsize);
    printf("%s ", tag);
    show((const char *)out);
    if (!canary_ok(out, outsize)) fputs(" OVERFLOW", stdout);
    putchar('\n');
    free(out);
}

int main(void) {
    static char buf[1 << 16];
    static char a[1 << 14], b[1 << 14], c[1 << 14];
    while (fgets(buf, sizeof buf, stdin) != NULL) {
        char *toks[8];
        size_t nt = 0;
        for (char *t = strtok(buf, " \r\n"); t != NULL && nt < 8; t = strtok(NULL, " \r\n")) toks[nt++] = t;
        if (nt == 0) continue;
        if (strcmp(toks[0], "RED") == 0 && nt == 5) {
            unhex(toks[3], a);
            unhex(toks[4], b);
            redact_and_print("RED", a, atoi(toks[2]) != 0, b, (size_t)atol(toks[1]));
        }
        else if (strcmp(toks[0], "CMD") == 0 && nt == 3) {
            size_t outsize = (size_t)atol(toks[1]);
            unhex(toks[2], a);
            unsigned char *out = malloc(outsize + 16);
            memset(out, 0xAA, outsize + 16);
            log_extract_command(a, (char *)out, outsize);
            fputs("CMD ", stdout);
            show((const char *)out);
            if (!canary_ok(out, outsize)) fputs(" OVERFLOW", stdout);
            putchar('\n');
            free(out);
        }
        else if (strcmp(toks[0], "PIPE") == 0 && (nt == 2 || nt == 3)) {
            unhex(toks[1], a);
            char command[COMMAND_NAME_SIZE];
            log_extract_command(a, command, sizeof command);
            fputs("PIPE cmd=", stdout);
            show(command);
            putchar('\n');
            redact_and_print("REQ", command, false, a, LOG_REDACTED_SIZE);
            if (nt == 3) {
                unhex(toks[2], c);
                redact_and_print("RES", command, true, c, LOG_REDACTED_SIZE);
            }
        }
        (void)b;
    }
    return 0;
}
