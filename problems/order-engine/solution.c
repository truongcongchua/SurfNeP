// Lời giải mẫu: tách lệnh bằng strtok_r, kiểm tra theo đúng thứ tự 400 -> 401 -> 404 -> 409.
#include <stdio.h>
#include <string.h>

#define NPROD 3

static const char *pid[NPROD] = {"P01", "P02", "P03"};
static const char *pname[NPROD] = {"Mouse", "Keyboard", "Monitor"};
static const long price[NPROD] = {100000, 200000, 2000000};
static long stock[NPROD] = {10, 20, 5};

// user01 .. user32
static int valid_user(const char *s) {
    if (strlen(s) != 6 || strncmp(s, "user", 4) != 0) return 0;
    if (s[4] < '0' || s[4] > '9' || s[5] < '0' || s[5] > '9') return 0;
    int n = (s[4] - '0') * 10 + (s[5] - '0');
    return n >= 1 && n <= 32;
}

// 1-9 chữ số, giá trị >= 1; trả về 0 nếu không hợp lệ
static long parse_qty(const char *s) {
    size_t len = strlen(s);
    if (len < 1 || len > 9) return 0;
    long v = 0;
    for (size_t i = 0; i < len; i++) {
        if (s[i] < '0' || s[i] > '9') return 0;
        v = v * 10 + (s[i] - '0');
    }
    return v;
}

static int find_product(const char *id) {
    for (int i = 0; i < NPROD; i++)
        if (strcmp(id, pid[i]) == 0) return i;
    return -1;
}

int main(void) {
    char line[8192];
    int logged_in = 0;
    puts("200 OK");
    while (fgets(line, sizeof line, stdin)) {
        size_t n = strcspn(line, "\n");
        line[n] = 0;
        if (n && line[n - 1] == '\r') line[n - 1] = 0;

        char *tok[4], *save = NULL;
        int nt = 0;
        for (char *t = strtok_r(line, " ", &save); t && nt < 4; t = strtok_r(NULL, " ", &save)) tok[nt++] = t;
        const char *cmd = nt ? tok[0] : "";

        if (nt == 2 && !strcmp(cmd, "LOGIN")) {
            if (valid_user(tok[1])) {
                logged_in = 1;
                puts("200 OK");
            } else {
                puts("403 INVALID_ACCOUNT");
            }
        } else if (nt == 1 && !strcmp(cmd, "LIST")) {
            if (!logged_in) {
                puts("401 NOT_LOGGED_IN");
            } else {
                puts("200 OK");
                for (int i = 0; i < NPROD; i++) printf("%s|%s|%ld|%ld\n", pid[i], pname[i], price[i], stock[i]);
                puts("END");
            }
        } else if (nt == 3 && !strcmp(cmd, "ORDER")) {
            long q = parse_qty(tok[2]);
            int p = find_product(tok[1]);
            if (q == 0) {
                puts("400 BAD_REQUEST");
            } else if (!logged_in) {
                puts("401 NOT_LOGGED_IN");
            } else if (p < 0) {
                puts("404 PRODUCT_NOT_FOUND");
            } else if (q > stock[p]) {
                puts("409 INSUFFICIENT_STOCK");
            } else {
                stock[p] -= q;
                printf("200 OK %ld\n", q * price[p]);
            }
        } else if (nt == 1 && !strcmp(cmd, "QUIT")) {
            puts("200 OK");
            break;
        } else {
            puts("400 BAD_REQUEST");
        }
    }
    return 0;
}
