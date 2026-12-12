// Harness của bộ chấm cho bài proj-vnpay-sign. Kịch bản (stdin), dữ liệu có khoảng trắng viết bằng hex ("." = rỗng):
//   ENC <outsize> <hex>
//   BUILD <outsize> <tmn> <secret> <payurl> <returnurl> <hold> <order> <amount> <created> <ip> <hex thông tin đơn>
//   VERIFY <secret> <hex query>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hmac_sha512.c"
#include "vnpay.h"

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

int main(void) {
    static char line[1 << 16], a[1 << 15], b[1 << 15];
    while (fgets(line, sizeof line, stdin) != NULL) {
        char *t[16];
        int nt = 0;
        for (char *p = strtok(line, " \r\n"); p != NULL && nt < 16; p = strtok(NULL, " \r\n")) t[nt++] = p;
        if (nt == 0) continue;
        if (strcmp(t[0], "ENC") == 0 && nt == 3) {
            size_t size = (size_t)atol(t[1]);
            unhex(t[2], a);
            char *out = malloc(size + 16);
            memset(out, 0xAA, size + 16);
            int st = vnpay_urlencode(a, out, size);
            printf("ENC %d", st);
            if (st == VNPAY_OK) printf(" %s", out);
            for (size_t i = size; i < size + 16; i++)
                if ((unsigned char)out[i] != 0xAA) {
                    printf(" OVERFLOW");
                    break;
                }
            putchar('\n');
            free(out);
        }
        else if (strcmp(t[0], "BUILD") == 0 && nt == 12) {
            size_t size = (size_t)atol(t[1]);
            vnpay_config_t cfg = { t[2], t[3], t[4], t[5], atoi(t[6]) };
            unhex(t[11], a);
            char *out = malloc(size + 16);
            memset(out, 0xAA, size + 16);
            int st = vnpay_build_url(&cfg, atol(t[7]), atol(t[8]), a, t[10], atol(t[9]), out, size);
            printf("BUILD %d", st);
            if (st == VNPAY_OK) printf(" %s", out);
            for (size_t i = size; i < size + 16; i++)
                if ((unsigned char)out[i] != 0xAA) {
                    printf(" OVERFLOW");
                    break;
                }
            putchar('\n');
            free(out);
        }
        else if (strcmp(t[0], "VERIFY") == 0 && nt == 3) {
            unhex(t[2], a);
            printf("VERIFY %d\n", vnpay_verify(t[1], a) ? 1 : 0);
        }
    }
    return 0;
}
