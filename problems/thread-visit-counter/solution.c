// Lời giải mẫu: mỗi client một luồng; "đọc - cộng - ghi" tệp counter.txt nằm trong vùng khóa mutex.
#include <arpa/inet.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;

static long next_visit(void) {
    pthread_mutex_lock(&lock);
    long v = 0;
    FILE *f = fopen("counter.txt", "r");
    if (f) {
        if (fscanf(f, "%ld", &v) != 1) v = 0;
        fclose(f);
    }
    v++;
    f = fopen("counter.txt", "w");
    if (f) {
        fprintf(f, "%ld\n", v);
        fclose(f);
    }
    pthread_mutex_unlock(&lock);
    return v;
}

void *client_thread(void *arg) {
    int fd = *(int *)arg;
    free(arg);
    char out[64];
    sprintf(out, "VISIT %ld\n", next_visit());
    send(fd, out, strlen(out), 0);
    close(fd);
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 2) {
        printf("Usage: %s <port>\n", argv[0]);
        return 1;
    }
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
    if (listen(listener, 128) == -1) {
        perror("listen() failed");
        return 1;
    }
    while (1) {
        int fd = accept(listener, NULL, NULL);
        if (fd < 0) continue;
        int *arg = malloc(sizeof(int));
        *arg = fd;
        pthread_t tid;
        if (pthread_create(&tid, NULL, client_thread, arg) != 0) {
            free(arg);
            close(fd);
            continue;
        }
        pthread_detach(tid);
    }
}
