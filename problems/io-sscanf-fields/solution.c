// Lời giải mẫu: strncmp nhận tiền tố, sscanf trên phần sau tiền tố; %[^|] cho trường có dấu cách, %n cho "phần còn lại".
#include <stdio.h>
#include <string.h>

int main(void) {
    char line[512];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        if (!strncmp(line, "SEARCH ", 7)) {
            char a[16], b[16], c[16];
            int n = 0;
            int r = sscanf(line + 7, "%15[^|]|%15[^|]|%15[^|]%n", a, b, c, &n);
            if (r == 3 && line[7 + n] == 0)
                printf("SEARCH [%s] [%s] [%s]\n", a, b, c);
            else
                puts("ERR");
        } else if (!strncmp(line, "LOGIN user=", 11)) {
            char u[32];
            int n = 0;
            int r = sscanf(line + 11, "%31[^ ] pass=%n", u, &n);
            const char *p = line + 11 + n;
            if (r == 1 && n > 0 && strlen(p) >= 1 && strlen(p) <= 63)
                printf("LOGIN [%s] [%s]\n", u, p);
            else
                puts("ERR");
        } else if (!strncmp(line, "PRICE ", 6)) {
            long long q, u;
            char x[2];
            int r = sscanf(line + 6, "%lld %lld %1s", &q, &u, x);
            if (r == 2 && q >= 0 && q <= 1000000000 && u >= 0 && u <= 1000000000)
                printf("PRICE total=%lld\n", q * u);
            else
                puts("ERR");
        } else {
            puts("ERR");
        }
    }
    return 0;
}
