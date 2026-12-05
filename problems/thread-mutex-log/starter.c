// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, pthread, sched)

int logbuf[80000];   // nhật ký chung: ô nào chưa ghi thì là -1
int n = 0;            // số ô đã ghi, cũng là chỉ số ô trống kế tiếp
int k;                // số lần mỗi luồng ghi
// TODO: khai báo mutex TOÀN CỤC (pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;)

void *worker(void *arg) {
    int id = *(int *)arg;
    // TODO: lặp k lần: khóa mutex; logbuf[n] = id; sched_yield(); n++; mở khóa mutex
    (void)id;
    return NULL;
}

int main(void) {
    int t;
    // TODO: scanf t, k; gán logbuf[i] = -1 cho mọi ô
    // TODO: tạo t luồng, luồng i nhận &ids[i] với ids[i] = i (mỗi luồng một ô riêng, không dùng &i)
    // TODO: pthread_join từng luồng
    // TODO: đếm count[i] = số ô trong logbuf[0..n-1] có giá trị i; in "thread i: count[i]" rồi "total: n"
    return 0;
}
