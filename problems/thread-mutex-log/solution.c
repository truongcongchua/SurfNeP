// Lời giải mẫu: "ghi log[n] rồi n++" là hai bước không tách rời, nên cả hai nằm trong một vùng khóa.
#include <pthread.h>
#include <sched.h>
#include <stdio.h>

int logbuf[80000];
int n = 0;
pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
int k;

void *worker(void *arg) {
    int id = *(int *)arg;
    for (int j = 0; j < k; j++) {
        pthread_mutex_lock(&lock);
        logbuf[n] = id;
        sched_yield();   // nhường CPU giữa hai bước, để lỗi chạy đua hiện ra chắc chắn
        n++;
        pthread_mutex_unlock(&lock);
    }
    return NULL;
}

int main(void) {
    int t;
    if (scanf("%d %d", &t, &k) != 2) return 0;
    for (int i = 0; i < 80000; i++) logbuf[i] = -1;

    int ids[16];
    pthread_t tid[16];
    for (int i = 0; i < t; i++) {
        ids[i] = i;
        pthread_create(&tid[i], NULL, worker, &ids[i]);
    }
    for (int i = 0; i < t; i++) pthread_join(tid[i], NULL);

    int count[16] = {0};
    for (int p = 0; p < n; p++) {
        if (logbuf[p] >= 0 && logbuf[p] < t) count[logbuf[p]]++;
    }
    for (int i = 0; i < t; i++) printf("thread %d: %d\n", i, count[i]);
    printf("total: %d\n", n);
    return 0;
}
