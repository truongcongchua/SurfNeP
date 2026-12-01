// Sai có chủ đích: logic đúng nhưng LIST luôn in tồn kho ban đầu (quên cập nhật sau ORDER).
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
int main(void) {
    char line[8192];
    int in = 0, st[3] = {10, 20, 5};
    puts("200 OK");
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        char c[16] = "", a[64] = "", b[64] = "", x[64] = "";
        int n = sscanf(line, "%15s %63s %63s %63s", c, a, b, x);
        if (n == 2 && !strcmp(c, "LOGIN")) {
            if (!strncmp(a, "user", 4) && strlen(a) == 6 && ((a[4] == '0' && a[5] >= '1' && a[5] <= '9') ||
                                                              ((a[4] == '1' || a[4] == '2') && a[5] >= '0' && a[5] <= '9') ||
                                                              (a[4] == '3' && (a[5] == '0' || a[5] == '1' || a[5] == '2')))) {
                in = 1;
                puts("200 OK");
            } else puts("403 INVALID_ACCOUNT");
        } else if (n == 1 && !strcmp(c, "LIST")) {
            if (!in) puts("401 NOT_LOGGED_IN");
            else puts("200 OK\nP01|Mouse|100000|10\nP02|Keyboard|200000|20\nP03|Monitor|2000000|5\nEND");
        } else if (n == 3 && !strcmp(c, "ORDER")) {
            int q = atoi(b), i = !strcmp(a, "P01") ? 0 : !strcmp(a, "P02") ? 1 : !strcmp(a, "P03") ? 2 : -1;
            long pr[3] = {100000, 200000, 2000000};
            if (q <= 0) puts("400 BAD_REQUEST");
            else if (!in) puts("401 NOT_LOGGED_IN");
            else if (i < 0) puts("404 PRODUCT_NOT_FOUND");
            else if (q > st[i]) puts("409 INSUFFICIENT_STOCK");
            else { st[i] -= q; printf("200 OK %ld\n", q * pr[i]); }
        } else if (n == 1 && !strcmp(c, "QUIT")) { puts("200 OK"); break; }
        else puts("400 BAD_REQUEST");
    }
    return 0;
}
