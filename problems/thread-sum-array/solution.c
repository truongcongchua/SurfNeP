// Lời giải mẫu: mỗi luồng một struct Task riêng (phần tử của mảng tasks), nên truyền &tasks[i] là an toàn.
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

long long a[100000];

typedef struct {
    int lo, hi;
    long long sum;
} Task;

void *worker(void *arg) {
    Task *t = (Task *)arg;
    t->sum = 0;
    for (int i = t->lo; i < t->hi; i++) t->sum += a[i];
    return NULL;
}

int main(void) {
    int n, t;
    if (scanf("%d %d", &n, &t) != 2) return 0;
    for (int i = 0; i < n; i++) scanf("%lld", &a[i]);

    Task tasks[16];
    pthread_t tid[16];
    for (int i = 0; i < t; i++) {
        tasks[i].lo = (int)((long long)i * n / t);
        tasks[i].hi = (int)((long long)(i + 1) * n / t);
        pthread_create(&tid[i], NULL, worker, &tasks[i]);
    }
    long long total = 0;
    for (int i = 0; i < t; i++) {
        pthread_join(tid[i], NULL);
        total += tasks[i].sum;
    }
    for (int i = 0; i < t; i++) printf("part %d: %lld\n", i, tasks[i].sum);
    printf("total: %lld\n", total);
    return 0;
}
