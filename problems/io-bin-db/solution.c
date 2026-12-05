// Lời giải mẫu: mọi lệnh đọc tuần tự tệp bằng fread; UPD/DEL nhớ vị trí byte rồi fseek+fwrite; COMPACT qua tệp tạm + rename.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "bindb.h"

static int parse_id(const char *s, int *v) {
    char *end;
    if (s[0] < '0' || s[0] > '9' || strlen(s) > 9) return 0;
    *v = (int)strtol(s, &end, 10);
    return *end == 0;
}

static int parse_bal(const char *s, double *v) {
    char *end;
    if (!(s[0] == '-' || (s[0] >= '0' && s[0] <= '9'))) return 0;
    *v = strtod(s, &end);
    return *end == 0;
}

// Tìm hàng còn sống có id; trả vị trí byte (hoặc -1) và chép hàng vào *out nếu out != NULL.
static long find_live(FILE *f, int id, Row *out) {
    Row r;
    long pos = 0;
    fseek(f, 0, SEEK_SET);
    while (fread(&r, sizeof r, 1, f) == 1) {
        if (!r.deleted && r.id == id) {
            if (out) *out = r;
            return pos;
        }
        pos += (long)sizeof r;
    }
    return -1;
}

static int count_live(FILE *f) {
    Row r;
    int k = 0;
    fseek(f, 0, SEEK_SET);
    while (fread(&r, sizeof r, 1, f) == 1) {
        if (!r.deleted) k++;
    }
    return k;
}

int bindb_run(const char *path, FILE *in, FILE *out) {
    FILE *f = fopen(path, "r+b");
    if (!f) f = fopen(path, "w+b");
    if (!f) return -1;
    char line[512];
    while (fgets(line, sizeof line, in)) {
        line[strcspn(line, "\r\n")] = 0;
        char *tok[8], *save;
        int nt = 0;
        for (char *t = strtok_r(line, " ", &save); t && nt < 8; t = strtok_r(NULL, " ", &save)) tok[nt++] = t;
        if (nt == 0) continue;
        Row r;
        int id;
        double bal;
        long pos;
        if (strcmp(tok[0], "ADD") == 0) {
            if (nt != 4 || !parse_id(tok[1], &id) || strlen(tok[2]) > 23 || !parse_bal(tok[3], &bal)) {
                fprintf(out, "ERR SYNTAX\n");
            } else if (find_live(f, id, NULL) >= 0) {
                fprintf(out, "ERR EXISTS\n");
            } else {
                memset(&r, 0, sizeof r);
                r.id = id;
                strcpy(r.name, tok[2]);
                r.balance = bal;
                fseek(f, 0, SEEK_END);
                fwrite(&r, sizeof r, 1, f);
                fflush(f);
                fprintf(out, "OK\n");
            }
        } else if (strcmp(tok[0], "GET") == 0) {
            if (nt != 2 || !parse_id(tok[1], &id)) fprintf(out, "ERR SYNTAX\n");
            else if (find_live(f, id, &r) < 0) fprintf(out, "ERR NOTFOUND\n");
            else fprintf(out, "OK %d %s %.2f\n", r.id, r.name, r.balance);
        } else if (strcmp(tok[0], "UPD") == 0) {
            if (nt != 3 || !parse_id(tok[1], &id) || !parse_bal(tok[2], &bal)) {
                fprintf(out, "ERR SYNTAX\n");
            } else if ((pos = find_live(f, id, &r)) < 0) {
                fprintf(out, "ERR NOTFOUND\n");
            } else {
                r.balance = bal;
                fseek(f, pos, SEEK_SET);
                fwrite(&r, sizeof r, 1, f);
                fflush(f);
                fprintf(out, "OK\n");
            }
        } else if (strcmp(tok[0], "DEL") == 0) {
            if (nt != 2 || !parse_id(tok[1], &id)) {
                fprintf(out, "ERR SYNTAX\n");
            } else if ((pos = find_live(f, id, &r)) < 0) {
                fprintf(out, "ERR NOTFOUND\n");
            } else {
                r.deleted = 1;
                fseek(f, pos, SEEK_SET);
                fwrite(&r, sizeof r, 1, f);
                fflush(f);
                fprintf(out, "OK\n");
            }
        } else if (strcmp(tok[0], "COUNT") == 0) {
            if (nt != 1) fprintf(out, "ERR SYNTAX\n");
            else fprintf(out, "OK %d\n", count_live(f));
        } else if (strcmp(tok[0], "LIST") == 0) {
            if (nt != 1) {
                fprintf(out, "ERR SYNTAX\n");
            } else {
                fprintf(out, "OK %d\n", count_live(f));
                fseek(f, 0, SEEK_SET);
                while (fread(&r, sizeof r, 1, f) == 1) {
                    if (!r.deleted) fprintf(out, "%d %s %.2f\n", r.id, r.name, r.balance);
                }
            }
        } else if (strcmp(tok[0], "COMPACT") == 0) {
            if (nt != 1) {
                fprintf(out, "ERR SYNTAX\n");
            } else {
                char tmp[300];
                snprintf(tmp, sizeof tmp, "%s.tmp", path);
                FILE *t = fopen(tmp, "wb");
                int removed = 0;
                fseek(f, 0, SEEK_SET);
                while (fread(&r, sizeof r, 1, f) == 1) {
                    if (r.deleted) removed++;
                    else fwrite(&r, sizeof r, 1, t);
                }
                fclose(t);
                fclose(f);
                rename(tmp, path);
                f = fopen(path, "r+b");
                if (!f) return -1;
                fprintf(out, "OK %d\n", removed);
            }
        } else if (strcmp(tok[0], "QUIT") == 0) {
            if (nt != 1) {
                fprintf(out, "ERR SYNTAX\n");
            } else {
                fprintf(out, "BYE\n");
                break;
            }
        } else {
            fprintf(out, "ERR UNKNOWN\n");
        }
    }
    int live = count_live(f);
    fclose(f);
    return live;
}
