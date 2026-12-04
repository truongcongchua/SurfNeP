// Lời giải mẫu: select() + bảng chỗ; chỗ được cấp là số nhỏ nhất còn trống và được trả lại khi client rời đi.
#include <arpa/inet.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <unistd.h>

#define BUF_SIZE 1024
#define MAX_SLOTS 64

int slot_fd[MAX_SLOTS];            // slot_fd[i]: fd của client giữ chỗ số i + 1, -1 = trống
char slot_buf[MAX_SLOTS][BUF_SIZE];
int slot_len[MAX_SLOTS];

// Xử lý một dòng của client ở chỗ i. Trả về 1 nếu phải đóng (QUIT).
static int handle_line(int i, char *line) {
    int n = strlen(line);
    if (n > 0 && line[n - 1] == '\r') line[n - 1] = 0;
    char out[BUF_SIZE];
    if (strcmp(line, "QUIT") == 0) {
        send(slot_fd[i], "BYE\n", 4, 0);
        return 1;
    }
    if (strcmp(line, "WHO") == 0) {
        sprintf(out, "YOU %d\n", i + 1);
    } else if (strcmp(line, "LIST") == 0) {
        strcpy(out, "USED");
        for (int k = 0; k < MAX_SLOTS; k++) {
            if (slot_fd[k] < 0) continue;
            char num[16];
            sprintf(num, " %d", k + 1);
            strcat(out, num);
        }
        strcat(out, "\n");
    } else {
        strcpy(out, "ERR\n");
    }
    send(slot_fd[i], out, strlen(out), 0);
    return 0;
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        printf("Usage: %s <port> <N>\n", argv[0]);
        return 1;
    }
    int limit = atoi(argv[2]);
    for (int i = 0; i < MAX_SLOTS; i++) slot_fd[i] = -1;

    int listener = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    int opt = 1;
    setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));
    struct sockaddr_in addr;
    addr.sin_family = AF_INET;
    addr.sin_port = htons(atoi(argv[1]));
    addr.sin_addr.s_addr = INADDR_ANY;
    if (bind(listener, (struct sockaddr *)&addr, sizeof(addr)) == -1) {
        perror("bind() failed");
        return 1;
    }
    if (listen(listener, 64) == -1) {
        perror("listen() failed");
        return 1;
    }

    fd_set read_fds;
    while (1) {
        FD_ZERO(&read_fds);
        FD_SET(listener, &read_fds);
        int max_fd = listener;
        for (int i = 0; i < MAX_SLOTS; i++) {
            if (slot_fd[i] < 0) continue;
            FD_SET(slot_fd[i], &read_fds);
            if (slot_fd[i] > max_fd) max_fd = slot_fd[i];
        }
        if (select(max_fd + 1, &read_fds, NULL, NULL, NULL) < 0) continue;

        if (FD_ISSET(listener, &read_fds)) {
            int fd = accept(listener, NULL, NULL);
            if (fd >= 0) {
                int slot = -1;
                for (int i = 0; i < limit && slot < 0; i++)  // chỗ trống nhỏ nhất trong 0 .. N-1
                    if (slot_fd[i] < 0) slot = i;
                if (slot < 0) {
                    send(fd, "FULL\n", 5, 0);
                    close(fd);
                } else {
                    slot_fd[slot] = fd;
                    slot_len[slot] = 0;
                    char out[32];
                    sprintf(out, "SLOT %d\n", slot + 1);
                    send(fd, out, strlen(out), 0);
                }
            }
        }

        for (int i = 0; i < MAX_SLOTS; i++) {
            if (slot_fd[i] < 0 || !FD_ISSET(slot_fd[i], &read_fds)) continue;
            char *buf = slot_buf[i];
            int k = recv(slot_fd[i], buf + slot_len[i], BUF_SIZE - 1 - slot_len[i], 0);
            int alive = k > 0;
            if (alive) {
                slot_len[i] += k;
                buf[slot_len[i]] = 0;
                char *start = buf, *nl;
                while (alive && (nl = strchr(start, '\n')) != NULL) {
                    *nl = 0;
                    alive = !handle_line(i, start);
                    start = nl + 1;
                }
                slot_len[i] -= start - buf;
                memmove(buf, start, slot_len[i]);
                if (slot_len[i] == BUF_SIZE - 1) slot_len[i] = 0;
            }
            if (!alive) {  // QUIT, client đóng (recv == 0) hoặc lỗi (-1): trả chỗ
                close(slot_fd[i]);
                slot_fd[i] = -1;
            }
        }
    }
}
