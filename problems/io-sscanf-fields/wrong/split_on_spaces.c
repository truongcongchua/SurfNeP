// SAI có chủ đích: tách mọi thứ theo dấu cách bằng strtok, nên trường SEARCH và mật khẩu có dấu cách bị cắt vụn.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    char line[512];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        char *cmd = strtok(line, " ");
        if (!cmd) { puts("ERR"); continue; }
        if (!strcmp(cmd, "SEARCH")) {
            char *t = strtok(NULL, "|");
            char *a = t, *b = strtok(NULL, "|"), *c = strtok(NULL, "|");
            if (a && b && c) printf("SEARCH [%s] [%s] [%s]\n", a, b, c); else puts("ERR");
        } else if (!strcmp(cmd, "LOGIN")) {
            char *u = strtok(NULL, " "), *p = strtok(NULL, " ");
            if (u && p && !strncmp(u, "user=", 5) && !strncmp(p, "pass=", 5)) printf("LOGIN [%s] [%s]\n", u + 5, p + 5);
            else puts("ERR");
        } else if (!strcmp(cmd, "PRICE")) {
            char *a = strtok(NULL, " "), *b = strtok(NULL, " ");
            if (a && b) printf("PRICE total=%lld\n", atoll(a) * atoll(b)); else puts("ERR");
        } else puts("ERR");
    }
    return 0;
}
