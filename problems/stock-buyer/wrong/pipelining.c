// Sai có chủ đích: gom nhiều BUY trong một lần send (mua 2 đơn một lượt) rồi đọc hai trả lời - pipelining.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>

static int sock;

static void fail(const char *why) {
    fprintf(stderr, "loi: %s\n", why);
    close(sock);
    exit(2);
}

// Gửi đủ len byte.
static void send_all(const char *data) {
    size_t len = strlen(data), sent = 0;
    while (sent < len) {
        ssize_t n = send(sock, data + sent, len - sent, 0);
        if (n <= 0) fail("khong gui duoc");
        sent += n;
    }
}

// Đọc một dòng (bỏ '\n'). Mỗi lượt chỉ có một dòng trả lời nên đọc từng byte là đủ.
static int read_line(char *line, int cap) {
    int len = 0;
    while (1) {
        char c;
        int n = recv(sock, &c, 1, 0);
        if (n <= 0) return -1;      // server đóng hoặc RST
        if (c == '\n') break;
        if (len >= cap - 1) return -1;  // dòng quá dài: không được tràn bộ đệm
        line[len++] = c;
    }
    line[len] = 0;
    return len;
}

// Chuỗi chỉ gồm 1..max_digits chữ số thập phân.
static int parse_uint(const char *s, long *out, int max_digits) {
    int len = strlen(s);
    if (len < 1 || len > max_digits) return 0;
    long v = 0;
    for (int i = 0; i < len; i++) {
        if (s[i] < '0' || s[i] > '9') return 0;
        v = v * 10 + (s[i] - '0');
    }
    *out = v;
    return 1;
}

// Gửi cmd, đọc một dòng, đòi dạng "<prefix><số>".
static long ask_number(const char *cmd, const char *prefix) {
    char line[256];
    long v;
    send_all(cmd);
    if (read_line(line, sizeof(line)) < 0) fail("server dong ket noi hoac tra loi qua dai");
    size_t pl = strlen(prefix);
    if (strncmp(line, prefix, pl) != 0 || !parse_uint(line + pl, &v, 9)) fail("tra loi sai khuon");
    return v;
}

int main(int argc, char *argv[]) {
    long k;
    if (argc != 4 || !parse_uint(argv[3], &k, 4) || k < 1) {
        fprintf(stderr, "usage: %s <ip> <port> <k: 1..9999>\n", argv[0]);
        return 1;
    }
    sock = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    struct sockaddr_in server_addr;
    server_addr.sin_family = AF_INET;
    server_addr.sin_port = htons(atoi(argv[2]));
    server_addr.sin_addr.s_addr = inet_addr(argv[1]);
    if (connect(sock, (struct sockaddr *)&server_addr, sizeof(server_addr)) == -1) {
        perror("connect");
        close(sock);
        return 1;
    }

    char cmd[32], line[256];
    long orders = 0;
    while (1) {
        snprintf(cmd, sizeof(cmd), "BUY %ld\n", k);
        send_all(cmd);
        if (orders == 0) send_all(cmd);
        if (read_line(line, sizeof(line)) < 0) fail("server dong ket noi hoac tra loi qua dai");
        if (strcmp(line, "SOLDOUT") == 0) break;
        long left;
        if (strncmp(line, "OK ", 3) == 0 && parse_uint(line + 3, &left, 9)) {
            orders++;
            printf("ORDER %ld: +%ld LEFT %ld\n", orders, k, left);
            fflush(stdout);
        } else {
            fail("tra loi cua BUY sai khuon");
        }
    }

    long left = ask_number("LEFT\n", "LEFT ");
    long mine = ask_number("MINE\n", "MINE ");
    send_all("QUIT\n");
    if (read_line(line, sizeof(line)) < 0 || strcmp(line, "BYE") != 0) fail("khong nhan duoc BYE");
    close(sock);

    long tickets = orders * k;
    if (mine != tickets) {
        printf("MISMATCH mine=%ld expected=%ld\n", mine, tickets);
        return 3;
    }
    printf("DONE orders=%ld tickets=%ld left=%ld\n", orders, tickets, left);
    return 0;
}
