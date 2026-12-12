// Lời giải mẫu: dòng đầu là T; mỗi dòng sau "<t> <user> <lệnh...>". Trước MỖI lệnh, nhả các lượt giữ đã hết hạn theo t.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_HOLDS 100000
#define MAX_SEATS 4

typedef enum { HELD, PAID, EXPIRED, REMOVED } State;
static const char *STATE_NAME[] = { "HELD", "PAID", "EXPIRED", "" };

typedef struct {
    int user;      // 1..32
    int flight;    // 0: VN101, 1: VJ202
    int nseats;
    int seat[MAX_SEATS];  // chỉ số ghế trong chuyến
    State state;
    long expire;
} Hold;

static const char *FLIGHT_NAME[] = { "VN101", "VJ202" };
static const char *SEAT_NAME[2][9] = {
    { "1A", "1B", "1C", "2A", "2B", "2C", "3A", "3B", "3C" },
    { "1A", "1B", "2A", "2B" },
};
static const int SEAT_COUNT[2] = { 9, 4 };

static Hold holds[MAX_HOLDS];
static int nholds;  // mã H<k> ứng với holds[k - 1]
static long hold_seconds;

static int find_flight(const char *s) {
    for (int i = 0; i < 2; i++)
        if (strcmp(s, FLIGHT_NAME[i]) == 0) return i;
    return -1;
}

static int find_seat(int flight, const char *s) {
    for (int i = 0; i < SEAT_COUNT[flight]; i++)
        if (strcmp(s, SEAT_NAME[flight][i]) == 0) return i;
    return -1;
}

// "user01".."user32" -> 1..32, sai -> 0
static int parse_user(const char *s) {
    if (strlen(s) != 6 || strncmp(s, "user", 4) != 0) return 0;
    if (s[4] < '0' || s[4] > '9' || s[5] < '0' || s[5] > '9') return 0;
    int n = (s[4] - '0') * 10 + (s[5] - '0');
    return n >= 1 && n <= 32 ? n : 0;
}

// 'H' + 1-5 chữ số, không bắt đầu bằng 0 -> số; sai -> 0
static int parse_hold_id(const char *s) {
    size_t len = strlen(s);
    if (len < 2 || len > 6 || s[0] != 'H' || s[1] == '0') return 0;
    int v = 0;
    for (size_t i = 1; i < len; i++) {
        if (s[i] < '0' || s[i] > '9') return 0;
        v = v * 10 + (s[i] - '0');
    }
    return v;
}

// "1A,2B" -> số ghế (1..4) và tên; sai cú pháp (rỗng, quá 4, trùng, sai dạng) -> 0
static int parse_seat_list(char *s, char *names[MAX_SEATS]) {
    int n = 0;
    char *save = NULL;
    // tự tách theo dấu phẩy để bắt được phần tử rỗng ("1A,")
    char *p = s;
    for (;;) {
        char *comma = strchr(p, ',');
        if (comma) *comma = 0;
        if (n == MAX_SEATS) return 0;
        if (strlen(p) != 2 || p[0] < '1' || p[0] > '9' || p[1] < 'A' || p[1] > 'Z') return 0;
        for (int i = 0; i < n; i++)
            if (strcmp(names[i], p) == 0) return 0;
        names[n++] = p;
        if (!comma) break;
        p = comma + 1;
    }
    (void)save;
    return n;
}

static int seat_taken(int flight, int seat) {
    for (int i = 0; i < nholds; i++) {
        Hold *h = &holds[i];
        if (h->flight != flight || (h->state != HELD && h->state != PAID)) continue;
        for (int k = 0; k < h->nseats; k++)
            if (h->seat[k] == seat) return 1;
    }
    return 0;
}

static void sweep(long now) {
    for (int i = 0; i < nholds; i++)
        if (holds[i].state == HELD && holds[i].expire <= now) holds[i].state = EXPIRED;
}

static void run(int user, long now, char *w[], int n) {
    const char *cmd = w[0];
    char *names[MAX_SEATS];
    int nseat = 0;

    // 400: cú pháp
    int kind;  // 1 SEATS, 2 HOLD, 3 PAY, 4 RELEASE, 5 MYHOLDS
    if (n == 2 && !strcmp(cmd, "SEATS")) kind = 1;
    else if (n == 3 && !strcmp(cmd, "HOLD") && (nseat = parse_seat_list(w[2], names)) > 0) kind = 2;
    else if (n == 2 && !strcmp(cmd, "PAY") && parse_hold_id(w[1])) kind = 3;
    else if (n == 2 && !strcmp(cmd, "RELEASE") && parse_hold_id(w[1])) kind = 4;
    else if (n == 1 && !strcmp(cmd, "MYHOLDS")) kind = 5;
    else {
        puts("400 BAD_REQUEST");
        return;
    }

    if (kind == 1) {
        int f = find_flight(w[1]);
        if (f < 0) {
            puts("409 CONFLICT FLIGHT_NOT_FOUND");
            return;
        }
        int first = 1;
        printf("200 OK ");
        for (int s = 0; s < SEAT_COUNT[f]; s++) {
            if (seat_taken(f, s)) continue;
            printf("%s%s", first ? "" : ",", SEAT_NAME[f][s]);
            first = 0;
        }
        if (first) printf("NONE");
        printf("\n");
    } else if (kind == 5) {
        int first = 1;
        printf("200 OK ");
        for (int i = 0; i < nholds; i++) {
            if (holds[i].user != user || holds[i].state == REMOVED) continue;
            printf("%sH%d:%s", first ? "" : ",", i + 1, STATE_NAME[holds[i].state]);
            first = 0;
        }
        if (first) printf("NONE");
        printf("\n");
    } else if (kind == 2) {
        int f = find_flight(w[1]);
        if (f < 0) {
            puts("409 CONFLICT FLIGHT_NOT_FOUND");
            return;
        }
        int idx[MAX_SEATS];
        for (int i = 0; i < nseat; i++) {
            idx[i] = find_seat(f, names[i]);
            if (idx[i] < 0) {
                puts("409 CONFLICT SEAT_NOT_FOUND");
                return;
            }
        }
        int pending = 0;
        for (int i = 0; i < nholds; i++)
            if (holds[i].user == user && holds[i].state == HELD) pending++;
        if (pending >= 2) {
            puts("409 CONFLICT TOO_MANY_HOLDS");
            return;
        }
        for (int i = 0; i < nseat; i++) {
            if (seat_taken(f, idx[i])) {
                puts("409 CONFLICT SEAT_UNAVAILABLE");
                return;
            }
        }
        if (nholds >= MAX_HOLDS) {
            puts("500 SERVER_ERROR");
            return;
        }
        Hold *h = &holds[nholds++];
        h->user = user;
        h->flight = f;
        h->nseats = nseat;
        for (int i = 0; i < nseat; i++) h->seat[i] = idx[i];
        h->state = HELD;
        h->expire = now + hold_seconds;
        printf("200 OK H%d\n", nholds);
    } else {
        int id = parse_hold_id(w[1]);
        if (id > nholds || holds[id - 1].user != user || holds[id - 1].state == REMOVED) {
            puts("409 CONFLICT HOLD_NOT_FOUND");
            return;
        }
        Hold *h = &holds[id - 1];
        if (h->state == PAID) {
            puts("409 CONFLICT ALREADY_PAID");
        } else if (h->state == EXPIRED) {
            puts("409 CONFLICT HOLD_EXPIRED");
        } else if (kind == 3) {
            h->state = PAID;
            printf("200 OK H%d PAID\n", id);
        } else {
            h->state = REMOVED;
            printf("200 OK H%d\n", id);
        }
    }
}

int main(void) {
    char line[8192];
    if (!fgets(line, sizeof line, stdin)) return 0;
    hold_seconds = atol(line);
    while (fgets(line, sizeof line, stdin)) {
        size_t len = strcspn(line, "\n");
        line[len] = 0;
        if (len && line[len - 1] == '\r') line[--len] = 0;

        char *w[8], *save = NULL;
        int n = 0;
        for (char *t = strtok_r(line, " ", &save); t && n < 8; t = strtok_r(NULL, " ", &save)) w[n++] = t;
        // mốc thời gian: 1-10 chữ số; không có thì không biết "bây giờ", trả 400 và không nhả gì
        int has_time = n > 0 && strlen(w[0]) <= 10;
        for (int i = 0; has_time && w[0][i]; i++)
            if (w[0][i] < '0' || w[0][i] > '9') has_time = 0;
        if (!has_time) {
            puts("400 BAD_REQUEST");
            continue;
        }
        long now = atol(w[0]);
        sweep(now);
        int user = n >= 3 ? parse_user(w[1]) : 0;
        if (n < 3 || !user) {
            puts("400 BAD_REQUEST");
            continue;
        }
        run(user, now, w + 2, n - 2);
    }
    return 0;
}
