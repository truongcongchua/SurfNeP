// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, string, unistd, arpa/inet, sys/socket, pthread)

pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;

// Đọc counter.txt (không có / rỗng / không phải số = 0), cộng 1, ghi lại, trả về giá trị mới.
// Cả "đọc - cộng - ghi" phải nằm trong MỘT vùng khóa mutex.
long next_visit(void) {
    // TODO
    return 0;
}

void *client_thread(void *arg) {
    // TODO: int fd = *(int *)arg; free(arg); n = next_visit(); gửi "VISIT <n>\n"; close(fd)
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s <port>\n", argv[0]);
        return 1;
    }
    // TODO: socket -> bind -> listen; vòng accept: malloc ô int, pthread_create, pthread_detach
    return 0;
}
