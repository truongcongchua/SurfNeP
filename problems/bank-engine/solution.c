// Lời giải mẫu: một phiên, đọc stdin theo dòng, tách thành phần bằng strtok_r, dữ liệu khai báo sẵn.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define NACC 5
#define HMAX 10

static const char *acc_no[NACC] = {"1001", "1002", "1003", "1004", "1005"};
static const char *acc_pin[NACC] = {"1111", "2222", "3333", "4444", "5555"};
static long long bal[NACC] = {5000000, 3000000, 1000000, 0, 200000};
static char hist[NACC][HMAX][64];  // cũ nhất ở chỉ số 0, mới nhất ở hcnt-1
static int hcnt[NACC];

static int find_acc(const char *s) {
    for (int i = 0; i < NACC; i++)
        if (strcmp(acc_no[i], s) == 0) return i;
    return -1;
}

static void add_hist(int a, const char *text) {
    if (hcnt[a] == HMAX) {
        memmove(hist[a][0], hist[a][1], (HMAX - 1) * sizeof hist[a][0]);
        hcnt[a]--;
    }
    strcpy(hist[a][hcnt[a]++], text);
}

// Số tiền hợp lệ: 1-9 chữ số thập phân, giá trị >= 1. Trả về -1 nếu sai.
static long parse_amount(const char *s) {
    size_t n = strlen(s);
    if (n < 1 || n > 9) return -1;
    for (size_t i = 0; i < n; i++)
        if (s[i] < '0' || s[i] > '9') return -1;
    long v = atol(s);
    return v >= 1 ? v : -1;
}

int main(void) {
    char line[8192];
    int me = -1;  // chỉ số tài khoản đang đăng nhập, -1 = chưa
    puts("200 OK");
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\n")] = 0;
        size_t L = strlen(line);
        if (L > 0 && line[L - 1] == '\r') line[L - 1] = 0;
        char *w[8];
        int n = 0;
        char *save, *tok = strtok_r(line, " ", &save);
        while (tok) {
            if (n < 8) w[n] = tok;
            n++;
            tok = strtok_r(NULL, " ", &save);
        }
        const char *cmd = n > 0 ? w[0] : "";
        if (!strcmp(cmd, "LOGIN") && n == 3) {
            int a = find_acc(w[1]);
            if (a >= 0 && !strcmp(acc_pin[a], w[2])) {
                me = a;
                puts("200 OK");
            } else puts("403 INVALID_ACCOUNT");
        } else if (!strcmp(cmd, "BALANCE") && n == 1) {
            if (me < 0) puts("401 NOT_LOGGED_IN");
            else printf("200 OK %lld\n", bal[me]);
        } else if (!strcmp(cmd, "TRANSFER") && n == 3) {
            long amt = parse_amount(w[2]);
            int to = find_acc(w[1]);
            if (amt < 0) puts("400 BAD_REQUEST");
            else if (me < 0) puts("401 NOT_LOGGED_IN");
            else if (to < 0) puts("404 ACCOUNT_NOT_FOUND");
            else if (to == me) puts("409 SAME_ACCOUNT");
            else if (amt > bal[me]) puts("409 INSUFFICIENT_FUNDS");
            else {
                bal[me] -= amt;
                bal[to] += amt;
                char t[64];
                snprintf(t, sizeof t, "OUT|%s|%ld", acc_no[to], amt);
                add_hist(me, t);
                snprintf(t, sizeof t, "IN|%s|%ld", acc_no[me], amt);
                add_hist(to, t);
                printf("200 OK %lld\n", bal[me]);
            }
        } else if (!strcmp(cmd, "HISTORY") && n == 1) {
            if (me < 0) puts("401 NOT_LOGGED_IN");
            else {
                printf("200 OK %d\n", hcnt[me]);
                for (int i = hcnt[me] - 1; i >= 0; i--) puts(hist[me][i]);  // mới nhất trước
            }
        } else if (!strcmp(cmd, "QUIT") && n == 1) {
            puts("200 OK");
            break;
        } else {
            puts("400 BAD_REQUEST");
        }
    }
    return 0;
}
