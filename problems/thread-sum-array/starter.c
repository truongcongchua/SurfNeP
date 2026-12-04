// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, pthread)

long long a[100000];

typedef struct {
    int lo, hi;        // luồng cộng a[lo .. hi-1]
    long long sum;     // kết quả của luồng
} Task;

void *worker(void *arg) {
    // TODO: Task *t = arg; cộng các phần tử a[lo..hi-1] vào t->sum; return NULL
    return NULL;
}

int main(void) {
    int n, t;
    // TODO: scanf n, t và n số vào a[]
    // TODO: Task tasks[16]; với mỗi i: lo = i*n/t, hi = (i+1)*n/t; pthread_create(&tid[i], NULL, worker, &tasks[i])
    // TODO: pthread_join từng luồng, rồi in "part i: sum" cho i = 0..t-1 và cuối cùng "total: S"
    return 0;
}
