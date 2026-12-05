// SAI có chủ đích: nạp cả tệp vào mảng tĩnh 1000 hàng, sửa trong RAM rồi ghi lại cả tệp; hỏng với tệp lớn hơn 1000 hàng.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "bindb.h"

int bindb_run(const char *path, FILE *in, FILE *out) {
    static Row rows[1000];
    int n = 0;
    FILE *f = fopen(path, "rb");
    if (f) {
        n = (int)fread(rows, sizeof(Row), 1000, f);
        fclose(f);
    }
    char line[512];
    while (fgets(line, sizeof line, in)) {
        line[strcspn(line, "\r\n")] = 0;
        int id;
        char name[64];
        double bal;
        if (sscanf(line, "ADD %d %63s %lf", &id, name, &bal) == 3) {
            int dup = 0;
            for (int i = 0; i < n; i++) if (!rows[i].deleted && rows[i].id == id) dup = 1;
            if (dup) { fprintf(out, "ERR EXISTS\n"); continue; }
            memset(&rows[n], 0, sizeof(Row));
            rows[n].id = id;
            snprintf(rows[n].name, sizeof rows[n].name, "%s", name);
            rows[n].balance = bal;
            n++;
            fprintf(out, "OK\n");
        } else if (!strcmp(line, "QUIT")) {
            fprintf(out, "BYE\n");
            break;
        } else {
            fprintf(out, "ERR UNKNOWN\n");
        }
    }
    f = fopen(path, "wb");
    if (!f) return -1;
    fwrite(rows, sizeof(Row), (size_t)n, f);
    fclose(f);
    int live = 0;
    for (int i = 0; i < n; i++) if (!rows[i].deleted) live++;
    return live;
}
