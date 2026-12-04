// Lời giải mẫu: một phiên, đọc stdin theo dòng, tách thành phần bằng strtok_r, dữ liệu khai báo sẵn.
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define NBOOK 6
#define LIMIT 3

static const char *code[NBOOK] = {"B01", "B02", "B03", "B04", "B05", "B06"};
static const char *title[NBOOK] = {"Lap_trinh_mang", "Mang_may_tinh", "He_dieu_hanh", "Co_so_du_lieu", "Lap_trinh_C", "Cau_truc_du_lieu"};
static int left[NBOOK] = {2, 1, 3, 1, 2, 1};

// Sách đang mượn của từng bạn đọc (1..32), theo thứ tự mượn: cũ nhất ở chỉ số 0.
static int loans_of[33][LIMIT];
static int nloans_of[33];

static int find_book(const char *s) {
    for (int i = 0; i < NBOOK; i++)
        if (strcmp(code[i], s) == 0) return i;
    return -1;
}

// "sv01".."sv32" -> 1..32, sai -> 0
static int reader_no(const char *s) {
    if (strlen(s) != 4 || s[0] != 's' || s[1] != 'v' || !isdigit((unsigned char)s[2]) || !isdigit((unsigned char)s[3])) return 0;
    int v = (s[2] - '0') * 10 + (s[3] - '0');
    return v >= 1 && v <= 32 ? v : 0;
}

static int contains_ci(const char *text, const char *kw) {
    size_t n = strlen(text), m = strlen(kw);
    for (size_t i = 0; i + m <= n; i++) {
        size_t j = 0;
        while (j < m && tolower((unsigned char)text[i + j]) == tolower((unsigned char)kw[j])) j++;
        if (j == m) return 1;
    }
    return 0;
}

int main(void) {
    char line[8192];
    int me = 0;  // số thứ tự bạn đọc đang đăng nhập, 0 = chưa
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
        if (!strcmp(cmd, "LOGIN") && n == 2) {
            int r = reader_no(w[1]);
            if (r) {
                me = r;
                puts("200 OK");
            } else puts("403 INVALID_ACCOUNT");
        } else if (!strcmp(cmd, "SEARCH") && n == 2) {
            int hits = 0;
            for (int i = 0; i < NBOOK; i++) hits += contains_ci(title[i], w[1]);
            if (!hits) puts("404 NOT_FOUND");
            else {
                puts("200 OK");
                for (int i = 0; i < NBOOK; i++)
                    if (contains_ci(title[i], w[1])) printf("%s|%s|%d\n", code[i], title[i], left[i]);
                puts("END");
            }
        } else if ((!strcmp(cmd, "BORROW") || !strcmp(cmd, "RETURN")) && n == 2) {
            int borrow = !strcmp(cmd, "BORROW");
            if (!me) {
                puts("401 NOT_LOGGED_IN");
                continue;
            }
            int b = find_book(w[1]);
            if (b < 0) {
                puts("404 BOOK_NOT_FOUND");
                continue;
            }
            int *mine = loans_of[me], *cnt = &nloans_of[me];
            int pos = -1;
            for (int i = 0; i < *cnt; i++)
                if (mine[i] == b) pos = i;
            if (borrow) {
                if (pos >= 0) puts("409 ALREADY_BORROWED");
                else if (*cnt >= LIMIT) puts("403 LIMIT_EXCEEDED");
                else if (left[b] == 0) puts("409 NOT_AVAILABLE");
                else {
                    left[b]--;
                    mine[(*cnt)++] = b;
                    puts("200 OK");
                }
            } else {
                if (pos < 0) puts("409 NOT_BORROWED");
                else {
                    for (int i = pos; i + 1 < *cnt; i++) mine[i] = mine[i + 1];  // giữ nguyên thứ tự các cuốn còn lại
                    (*cnt)--;
                    left[b]++;
                    puts("200 OK");
                }
            }
        } else if (!strcmp(cmd, "MYBOOKS") && n == 1) {
            if (!me) puts("401 NOT_LOGGED_IN");
            else {
                puts("200 OK");
                for (int i = 0; i < nloans_of[me]; i++) printf("%s|%s\n", code[loans_of[me][i]], title[loans_of[me][i]]);
                puts("END");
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
