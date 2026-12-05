// Lời giải mẫu (prethreading): luồng chính tạo sẵn K luồng; mỗi luồng lặp accept -> phục vụ -> close -> accept...
// Luồng chính không accept, chỉ chờ (pthread_join) để tiến trình không thoát.
#include <arpa/inet.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

int listener;

void *worker(void *arg) {
    int idx = *(int *)arg;
    free(arg);
    char buf[4096];
    while (1) {
        int fd = accept(listener, NULL, NULL);
        if (fd < 0) continue;
        char hello[32];
        sprintf(hello, "WELCOME %d\n", idx);
        send(fd, hello, strlen(hello), 0);
        int n;
        while ((n = recv(fd, buf, sizeof(buf) - 1, 0)) > 0) {
            send(fd, buf, n, 0);
        }
        close(fd);
    }
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        printf("Usage: %s <port> <K>\n", argv[0]);
        return 1;
    }
    int k = atoi(argv[2]);

    listener = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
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

    pthread_t tid[32];
    for (int i = 0; i < k; i++) {
        int *p = malloc(sizeof(int));
        *p = i + 1;
        pthread_create(&tid[i], NULL, worker, p);
    }
    for (int i = 0; i < k; i++) pthread_join(tid[i], NULL);
    return 0;
}
