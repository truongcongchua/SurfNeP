// Lời giải mẫu: mỗi dòng "<ai> <lệnh...>" -> một dòng phản hồi. Đơn hàng giữ trong mảng.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_ORDERS 10000

typedef enum { PENDING, PAID, FAILED, CANCELLED } State;
static const char *STATE_NAME[] = { "PENDING", "PAID", "FAILED", "CANCELLED" };

typedef struct {
    char owner[8];
    long amount;
    State state;
} Order;

static Order orders[MAX_ORDERS];
static int norders;

// 1-9 chữ số, giá trị >= 1; không hợp lệ -> 0
static long parse_amount(const char *s) {
    size_t len = strlen(s);
    if (len < 1 || len > 9) return 0;
    long v = 0;
    for (size_t i = 0; i < len; i++) {
        if (s[i] < '0' || s[i] > '9') return 0;
        v = v * 10 + (s[i] - '0');
    }
    return v;
}

// "ORD" + đúng 4 chữ số -> 0..9999; sai cú pháp -> -1
static int parse_code(const char *s) {
    if (strlen(s) != 7 || strncmp(s, "ORD", 3) != 0) return -1;
    int v = 0;
    for (int i = 3; i < 7; i++) {
        if (s[i] < '0' || s[i] > '9') return -1;
        v = v * 10 + (s[i] - '0');
    }
    return v;
}

static int valid_account(const char *s) {
    if (strcmp(s, "bank") == 0) return 1;
    if (strlen(s) != 6 || strncmp(s, "user", 4) != 0) return 0;
    if (s[4] < '0' || s[4] > '9' || s[5] < '0' || s[5] > '9') return 0;
    int n = (s[4] - '0') * 10 + (s[5] - '0');
    return n >= 1 && n <= 32;
}

static void run(const char *who, char *w[], int n) {
    int bank = strcmp(who, "bank") == 0;
    const char *cmd = w[0];

    // 400: cú pháp
    int kind;  // 1 ORDER, 2 STATUS, 3 LIST, 4 CANCEL, 5 CONFIRM
    if (n == 2 && !strcmp(cmd, "ORDER") && parse_amount(w[1])) kind = 1;
    else if (n == 2 && !strcmp(cmd, "STATUS") && parse_code(w[1]) >= 0) kind = 2;
    else if (n == 1 && !strcmp(cmd, "LIST")) kind = 3;
    else if (n == 2 && !strcmp(cmd, "CANCEL") && parse_code(w[1]) >= 0) kind = 4;
    else if (n == 4 && !strcmp(cmd, "CONFIRM") && parse_code(w[1]) >= 0 && parse_amount(w[2]) &&
             (!strcmp(w[3], "SUCCESS") || !strcmp(w[3], "FAIL"))) kind = 5;
    else {
        puts("400 BAD_REQUEST");
        return;
    }

    // 401 FORBIDDEN: sai vai trò
    if ((kind == 5 && !bank) || ((kind == 1 || kind == 3 || kind == 4) && bank)) {
        puts("401 UNAUTHORIZED FORBIDDEN");
        return;
    }

    if (kind == 1) {
        if (norders >= MAX_ORDERS - 1) {
            puts("500 SERVER_ERROR");
            return;
        }
        Order *o = &orders[norders++];
        snprintf(o->owner, sizeof o->owner, "%s", who);
        o->amount = parse_amount(w[1]);
        o->state = PENDING;
        printf("200 OK ORD%04d\n", norders);
        return;
    }
    if (kind == 3) {
        int first = 1;
        printf("200 OK ");
        for (int i = 0; i < norders; i++) {
            if (strcmp(orders[i].owner, who) != 0) continue;
            printf("%sORD%04d:%s", first ? "" : ",", i + 1, STATE_NAME[orders[i].state]);
            first = 0;
        }
        if (first) printf("NONE");
        printf("\n");
        return;
    }

    int k = parse_code(w[1]);
    if (k < 1 || k > norders) {
        puts("409 CONFLICT ORDER_NOT_FOUND");
        return;
    }
    Order *o = &orders[k - 1];
    if (kind == 2) {
        if (!bank && strcmp(o->owner, who) != 0) puts("409 CONFLICT NOT_YOUR_ORDER");
        else printf("200 OK ORD%04d %s %ld\n", k, STATE_NAME[o->state], o->amount);
    } else if (kind == 4) {
        if (strcmp(o->owner, who) != 0) puts("409 CONFLICT NOT_YOUR_ORDER");
        else if (o->state != PENDING) puts("409 CONFLICT ALREADY_FINAL");
        else {
            o->state = CANCELLED;
            printf("200 OK ORD%04d CANCELLED\n", k);
        }
    } else {
        State result = strcmp(w[3], "SUCCESS") == 0 ? PAID : FAILED;
        if (parse_amount(w[2]) != o->amount) {
            puts("409 CONFLICT AMOUNT_MISMATCH");
        } else if (o->state == PENDING) {
            o->state = result;
            printf("200 OK ORD%04d %s\n", k, STATE_NAME[result]);
        } else if (o->state == result) {
            printf("200 OK ORD%04d %s ALREADY\n", k, STATE_NAME[result]);
        } else {
            puts("409 CONFLICT ALREADY_FINAL");
        }
    }
}

int main(void) {
    char line[8192];
    while (fgets(line, sizeof line, stdin)) {
        size_t len = strcspn(line, "\n");
        line[len] = 0;
        if (len && line[len - 1] == '\r') line[--len] = 0;

        char *w[8], *save = NULL;
        int n = 0;
        for (char *t = strtok_r(line, " ", &save); t && n < 8; t = strtok_r(NULL, " ", &save)) w[n++] = t;
        if (n < 2 || !valid_account(w[0])) {
            puts("400 BAD_REQUEST");
            continue;
        }
        run(w[0], w + 1, n - 1);
    }
    return 0;
}
