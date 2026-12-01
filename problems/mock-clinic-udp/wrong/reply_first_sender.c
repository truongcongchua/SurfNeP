// Sai có chủ đích: trả lời về địa chỉ của người gửi ĐẦU TIÊN (lưu lại một lần) thay vì người vừa gửi.
// Phiên đăng nhập gắn với địa chỉ (IP, cổng) người gửi; lịch khám gắn với bệnh nhân.
#include <arpa/inet.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define MAX_SESSIONS 32
#define NDOC 3
#define NSLOT 8

typedef struct {
    int used;
    struct sockaddr_in addr;
    int patient;  // 1..32
} Session;

static Session ses[MAX_SESSIONS];
static int owner[NDOC][NSLOT];  // 0: trống, ngược lại số bệnh nhân
static const char *slot_name[NSLOT] = {"08:00", "08:30", "09:00", "09:30", "10:00", "10:30", "11:00", "11:30"};

static int same_addr(const struct sockaddr_in *a, const struct sockaddr_in *b) {
    return a->sin_addr.s_addr == b->sin_addr.s_addr && a->sin_port == b->sin_port;
}

static Session *find_session(const struct sockaddr_in *a) {
    for (int i = 0; i < MAX_SESSIONS; i++)
        if (ses[i].used && same_addr(&ses[i].addr, a)) return &ses[i];
    return NULL;
}

// bn01 .. bn32 -> 1..32; sai -> 0
static int parse_patient(const char *s) {
    if (strlen(s) != 4 || s[0] != 'b' || s[1] != 'n') return 0;
    if (s[2] < '0' || s[2] > '9' || s[3] < '0' || s[3] > '9') return 0;
    int n = (s[2] - '0') * 10 + (s[3] - '0');
    return n >= 1 && n <= 32 ? n : 0;
}

static int find_doctor(const char *s) {
    if (!strcmp(s, "D1")) return 0;
    if (!strcmp(s, "D2")) return 1;
    if (!strcmp(s, "D3")) return 2;
    return -1;
}

static int time_format_ok(const char *s) {
    if (strlen(s) != 5 || s[2] != ':') return 0;
    for (int i = 0; i < 5; i++)
        if (i != 2 && (s[i] < '0' || s[i] > '9')) return 0;
    return 1;
}

static int find_slot(const char *s) {
    for (int i = 0; i < NSLOT; i++)
        if (!strcmp(s, slot_name[i])) return i;
    return -1;
}

// Xử lý một yêu cầu, ghi phản hồi (các dòng, mỗi dòng kết thúc bằng '\n') vào out.
static void handle(const struct sockaddr_in *from, char *line, char *out, size_t cap) {
    char *tok[4], *save = NULL;
    int nt = 0;
    for (char *t = strtok_r(line, " ", &save); t && nt < 4; t = strtok_r(NULL, " ", &save)) tok[nt++] = t;
    const char *cmd = nt ? tok[0] : "";
    Session *s = find_session(from);
    int me = s ? s->patient : 0;

    if (nt == 2 && !strcmp(cmd, "LOGIN")) {
        int p = parse_patient(tok[1]);
        if (!p) {
            snprintf(out, cap, "403 INVALID_ACCOUNT\n");
            return;
        }
        if (!s) {
            for (int i = 0; i < MAX_SESSIONS && !s; i++)
                if (!ses[i].used) s = &ses[i];
            if (!s) {
                snprintf(out, cap, "503 SERVER_BUSY\n");
                return;
            }
            s->used = 1;
            s->addr = *from;
        }
        s->patient = p;
        snprintf(out, cap, "200 OK\n");
    } else if (nt == 2 && !strcmp(cmd, "SLOTS")) {
        int d = find_doctor(tok[1]);
        if (d < 0) {
            snprintf(out, cap, "404 DOCTOR_NOT_FOUND\n");
            return;
        }
        strcpy(out, "200 OK\n");
        for (int i = 0; i < NSLOT; i++)
            if (!owner[d][i]) {
                strcat(out, slot_name[i]);
                strcat(out, "\n");
            }
        strcat(out, "END\n");
    } else if (nt == 3 && (!strcmp(cmd, "BOOK") || !strcmp(cmd, "CANCEL"))) {
        int d = find_doctor(tok[1]), t = find_slot(tok[2]);
        if (!time_format_ok(tok[2])) snprintf(out, cap, "400 BAD_REQUEST\n");
        else if (!me) snprintf(out, cap, "401 NOT_LOGGED_IN\n");
        else if (d < 0) snprintf(out, cap, "404 DOCTOR_NOT_FOUND\n");
        else if (t < 0) snprintf(out, cap, "404 SLOT_NOT_FOUND\n");
        else if (!strcmp(cmd, "BOOK")) {
            int has = 0;
            for (int i = 0; i < NSLOT; i++)
                if (owner[d][i] == me) has = 1;
            if (has) snprintf(out, cap, "409 ALREADY_BOOKED\n");
            else if (owner[d][t]) snprintf(out, cap, "409 SLOT_TAKEN\n");
            else {
                owner[d][t] = me;
                snprintf(out, cap, "200 OK\n");
            }
        } else {
            if (owner[d][t] != me) snprintf(out, cap, "403 NOT_YOURS\n");
            else {
                owner[d][t] = 0;
                snprintf(out, cap, "200 OK\n");
            }
        }
    } else if (nt == 1 && !strcmp(cmd, "MINE")) {
        if (!me) {
            snprintf(out, cap, "401 NOT_LOGGED_IN\n");
            return;
        }
        strcpy(out, "200 OK\n");
        char row[32];
        for (int d = 0; d < NDOC; d++)
            for (int i = 0; i < NSLOT; i++)
                if (owner[d][i] == me) {
                    snprintf(row, sizeof row, "D%d|%s\n", d + 1, slot_name[i]);
                    strcat(out, row);
                }
        strcat(out, "END\n");
    } else if (nt == 1 && !strcmp(cmd, "QUIT")) {
        if (s) s->used = 0;
        snprintf(out, cap, "200 OK\n");
    } else {
        snprintf(out, cap, "400 BAD_REQUEST\n");
    }
}

int main(int argc, char *argv[]) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s <port>\n", argv[0]);
        return 1;
    }
    int sock = socket(AF_INET, SOCK_DGRAM, 0);
    struct sockaddr_in addr = {0};
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_ANY);
    addr.sin_port = htons(atoi(argv[1]));
    if (bind(sock, (struct sockaddr *)&addr, sizeof addr) < 0) {
        perror("bind");
        return 1;
    }
    char buf[4096], out[1024];
    for (;;) {
        struct sockaddr_in from;
        socklen_t len = sizeof from;
        int n = recvfrom(sock, buf, sizeof buf - 1, 0, (struct sockaddr *)&from, &len);
        if (n < 0) continue;
        buf[n] = 0;
        if (n && buf[n - 1] == '\n') buf[--n] = 0;
        if (n && buf[n - 1] == '\r') buf[--n] = 0;
        static struct sockaddr_in first;
        static int have_first = 0;
        if (!have_first) {
            first = from;
            have_first = 1;
        }
        handle(&from, buf, out, sizeof out);
        sendto(sock, out, strlen(out), 0, (struct sockaddr *)&first, len);
    }
}
