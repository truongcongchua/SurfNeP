// SAI có chủ đích: ghi thẳng vào tệp theo từng lệnh (ADD nối thêm, DEL/SET không sửa tệp) thay vì nạp-sửa-ghi lại.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int db_run(const char *path, FILE *in, FILE *out) {
    char line[512];
    int n = 0;
    while (fgets(line, sizeof line, in)) {
        line[strcspn(line, "\r\n")] = 0;
        char cmd[16], u[64], p[64];
        long long b;
        if (sscanf(line, "%15s", cmd) != 1) continue;
        if (!strcmp(cmd, "ADD") && sscanf(line, "ADD %63s %63s %lld", u, p, &b) == 3) {
            FILE *f = fopen(path, "a");
            if (f) { fprintf(f, "%s %s %lld\n", u, p, b); fclose(f); }
            n++;
            fprintf(out, "OK\n");
        } else if (!strcmp(cmd, "QUIT")) {
            fprintf(out, "BYE\n");
            break;
        } else {
            fprintf(out, "ERR UNKNOWN\n");
        }
    }
    return n;
}
