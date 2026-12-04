// Lời giải mẫu: bảng phiên theo địa chỉ nguồn (IP + cổng); mỗi datagram được trả lời bằng đúng một datagram.
#include <arpa/inet.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define MAX_SESSIONS 64
#define BUF_SIZE 2048

typedef struct {
    struct sockaddr_in addr;
    int used;
    int slot;  // số thứ tự 1..N, nhỏ nhất còn trống lúc đăng ký
} Session;

Session sessions[MAX_SESSIONS];

static Session *find(const struct sockaddr_in *a) {
    for (int i = 0; i < MAX_SESSIONS; i++)
        if (sessions[i].used && sessions[i].addr.sin_addr.s_addr == a->sin_addr.s_addr && sessions[i].addr.sin_port == a->sin_port)
            return &sessions[i];
    return NULL;
}

static int count_sessions(void) {
    int n = 0;
    for (int i = 0; i < MAX_SESSIONS; i++) n += sessions[i].used;
    return n;
}

// Số chỗ nhỏ nhất trong 1..limit chưa có phiên nào giữ; 0 nếu hết chỗ.
static int lowest_free_slot(int limit) {
    for (int s = 1; s <= limit; s++) {
        int taken = 0;
        for (int i = 0; i < MAX_SESSIONS; i++)
            if (sessions[i].used && sessions[i].slot == s) taken = 1;
        if (!taken) return s;
    }
    return 0;
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        printf("Usage: %s <port> <N>\n", argv[0]);
        return 1;
    }
    int limit = atoi(argv[2]);
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    struct sockaddr_in addr;
    memset(&addr, 0, sizeof addr);
    addr.sin_family = AF_INET;
    addr.sin_port = htons(atoi(argv[1]));
    addr.sin_addr.s_addr = INADDR_ANY;
    if (bind(fd, (struct sockaddr *)&addr, sizeof addr) == -1) {
        perror("bind() failed");
        return 1;
    }

    char buf[BUF_SIZE], out[BUF_SIZE + 64];
    while (1) {
        struct sockaddr_in peer;
        socklen_t plen = sizeof peer;
        int n = recvfrom(fd, buf, BUF_SIZE - 1, 0, (struct sockaddr *)&peer, &plen);
        if (n < 0) continue;
        buf[n] = 0;
        if (n > 0 && buf[n - 1] == '\n') buf[--n] = 0;   // bỏ đúng một '\n' rồi đúng một '\r' cuối datagram
        if (n > 0 && buf[n - 1] == '\r') buf[--n] = 0;

        Session *me = find(&peer);
        if (strcmp(buf, "HELLO") == 0) {
            if (me) {
                strcpy(out, "ERR ALREADY");
            } else {
                int slot = count_sessions() < limit ? lowest_free_slot(limit) : 0;
                if (!slot) {
                    strcpy(out, "FULL");
                } else {
                    for (int i = 0; i < MAX_SESSIONS; i++) {
                        if (sessions[i].used) continue;
                        sessions[i].used = 1;
                        sessions[i].addr = peer;
                        sessions[i].slot = slot;
                        break;
                    }
                    sprintf(out, "WELCOME %d", slot);
                }
            }
        } else if (strncmp(buf, "SAY ", 4) == 0) {
            if (!me) strcpy(out, "ERR NOT_REGISTERED");
            else sprintf(out, "ECHO %s", buf + 4);
        } else if (strcmp(buf, "COUNT") == 0) {
            if (!me) strcpy(out, "ERR NOT_REGISTERED");
            else sprintf(out, "COUNT %d", count_sessions());
        } else if (strcmp(buf, "BYE") == 0) {
            if (!me) {
                strcpy(out, "ERR NOT_REGISTERED");
            } else {
                me->used = 0;
                strcpy(out, "GOODBYE");
            }
        } else {
            strcpy(out, "ERR UNKNOWN");
        }
        sendto(fd, out, strlen(out), 0, (struct sockaddr *)&peer, plen);
    }
}
