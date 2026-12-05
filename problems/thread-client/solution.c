// Lời giải mẫu theo 3-Chap3/L4-MultiThreading/pthread_client.c:
//   luồng chính: đọc bàn phím (read) rồi send; luồng phụ: recv rồi in ra stdout.
// Khác bản của thầy: khi server đóng, luồng phụ gọi exit(0) để luồng chính (đang chờ bàn phím) cũng kết thúc.
#include <arpa/inet.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

int sock;

void *recv_thread(void *arg) {
    char buf[4096];
    while (1) {
        int n = recv(sock, buf, sizeof(buf), 0);
        if (n <= 0) break;            // 0: server đóng; -1: lỗi (ví dụ RST)
        fwrite(buf, 1, n, stdout);    // đúng từng byte (có thể có 0x00)
        fflush(stdout);               // in ngay cả khi chưa có '\n'
    }
    exit(0);                          // kết thúc cả tiến trình, kể cả luồng chính đang kẹt ở read()
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        printf("Usage: %s <ip> <port>\n", argv[0]);
        return 1;
    }
    sock = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    struct sockaddr_in addr;
    addr.sin_family = AF_INET;
    addr.sin_port = htons(atoi(argv[2]));
    addr.sin_addr.s_addr = inet_addr(argv[1]);
    if (connect(sock, (struct sockaddr *)&addr, sizeof(addr)) == -1) {
        perror("connect");
        close(sock);
        exit(EXIT_FAILURE);
    }

    pthread_t tid;
    if (pthread_create(&tid, NULL, recv_thread, NULL) != 0) {
        perror("pthread_create");
        return 1;
    }
    pthread_detach(tid);

    char buf[4096];
    while (1) {
        int n = read(STDIN_FILENO, buf, sizeof(buf));
        if (n <= 0) break;            // EOF (Ctrl+D): đóng kết nối và thoát
        send(sock, buf, n, 0);
    }
    close(sock);
    return 0;
}
