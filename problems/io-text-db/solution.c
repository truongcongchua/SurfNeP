// Lời giải mẫu: nạp hết rồi đóng tệp, xử lý lệnh trong RAM, cuối cùng ghi lại bằng "w".
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAXU 1000

typedef struct {
    char user[32], pass[32];
    long long bal;
} Acc;

static int find_user(const Acc *db, int n, const char *u) {
    for (int i = 0; i < n; i++)
        if (strcmp(db[i].user, u) == 0) return i;
    return -1;
}

static int parse_ll(const char *s, long long *v) {
    char *end;
    if (!*s) return 0;
    *v = strtoll(s, &end, 10);
    return *end == 0 && (s[0] == '-' || (s[0] >= '0' && s[0] <= '9'));
}

int db_run(const char *path, FILE *in, FILE *out) {
    static Acc db[MAXU];
    int n = 0;
    FILE *f = fopen(path, "r");
    if (f) {
        char line[256];
        while (fgets(line, sizeof line, f)) {
            Acc t;
            char extra[2];
            if (sscanf(line, "%31s %31s %lld %1s", t.user, t.pass, &t.bal, extra) == 3 && n < MAXU) db[n++] = t;
        }
        fclose(f);
    }

    char line[512];
    while (fgets(line, sizeof line, in)) {
        line[strcspn(line, "\r\n")] = 0;
        char *tok[8], *save;
        int nt = 0;
        for (char *t = strtok_r(line, " ", &save); t && nt < 8; t = strtok_r(NULL, " ", &save)) tok[nt++] = t;
        if (nt == 0) continue;
        long long bal;
        if (strcmp(tok[0], "GET") == 0) {
            if (nt != 2 || strlen(tok[1]) > 31) { fprintf(out, "ERR SYNTAX\n"); continue; }
            int i = find_user(db, n, tok[1]);
            if (i < 0) fprintf(out, "ERR NOUSER\n");
            else fprintf(out, "OK %s %lld\n", db[i].pass, db[i].bal);
        } else if (strcmp(tok[0], "ADD") == 0) {
            if (nt != 4 || strlen(tok[1]) > 31 || strlen(tok[2]) > 31 || !parse_ll(tok[3], &bal)) { fprintf(out, "ERR SYNTAX\n"); continue; }
            if (find_user(db, n, tok[1]) >= 0) fprintf(out, "ERR EXISTS\n");
            else if (n >= MAXU) fprintf(out, "ERR FULL\n");
            else {
                strcpy(db[n].user, tok[1]);
                strcpy(db[n].pass, tok[2]);
                db[n].bal = bal;
                n++;
                fprintf(out, "OK\n");
            }
        } else if (strcmp(tok[0], "SET") == 0) {
            if (nt != 3 || strlen(tok[1]) > 31 || !parse_ll(tok[2], &bal)) { fprintf(out, "ERR SYNTAX\n"); continue; }
            int i = find_user(db, n, tok[1]);
            if (i < 0) fprintf(out, "ERR NOUSER\n");
            else { db[i].bal = bal; fprintf(out, "OK\n"); }
        } else if (strcmp(tok[0], "DEL") == 0) {
            if (nt != 2 || strlen(tok[1]) > 31) { fprintf(out, "ERR SYNTAX\n"); continue; }
            int i = find_user(db, n, tok[1]);
            if (i < 0) fprintf(out, "ERR NOUSER\n");
            else {
                memmove(&db[i], &db[i + 1], (size_t)(n - i - 1) * sizeof db[0]);
                n--;
                fprintf(out, "OK\n");
            }
        } else if (strcmp(tok[0], "QUIT") == 0) {
            if (nt != 1) { fprintf(out, "ERR SYNTAX\n"); continue; }
            fprintf(out, "BYE\n");
            break;
        } else {
            fprintf(out, "ERR UNKNOWN\n");
        }
    }

    FILE *w = fopen(path, "w");
    if (!w) return -1;
    for (int i = 0; i < n; i++) fprintf(w, "%s %s %lld\n", db[i].user, db[i].pass, db[i].bal);
    fclose(w);
    return n;
}
