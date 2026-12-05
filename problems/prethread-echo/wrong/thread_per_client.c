// Sai có chủ đích: không tạo sẵn K luồng, mà tạo một luồng mới cho MỖI client (như pthread_server.c).
// Client thứ K+1 vẫn được phục vụ ngay, và số luồng không phải K + 1.
#include <arpa/inet.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

int counter = 0;

void *handle(void *arg) {
    int fd = *(int *)arg;
    free(arg);
    char buf[4096], hello[32];
    pthread_t me = pthread_self();
    sprintf(hello, "WELCOME %d\n", (int)(me % 4) + 1);
    send(fd, hello, strlen(hello), 0);
    int n;
    while ((n = recv(fd, buf, sizeof(buf), 0)) > 0) send(fd, buf, n, 0);
    close(fd);
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 3) return 1;
    int listener = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    int opt = 1;
    setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));
    struct sockaddr_in addr;
    addr.sin_family = AF_INET;
    addr.sin_port = htons(atoi(argv[1]));
    addr.sin_addr.s_addr = INADDR_ANY;
    bind(listener, (struct sockaddr *)&addr, sizeof(addr));
    listen(listener, 64);
    while (1) {
        int fd = accept(listener, NULL, NULL);
        if (fd < 0) continue;
        int *p = malloc(sizeof(int));
        *p = fd;
        pthread_t t;
        pthread_create(&t, NULL, handle, p);
        pthread_detach(t);
    }
}
