// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, string, unistd, arpa/inet, sys/socket, pthread)

#define MAX_MSG 1000
#define MAX_LEN 100

// Bảng tin dùng chung của MỌI luồng: phải khóa mutex mỗi lần đọc hoặc ghi.
char msgs[MAX_MSG][MAX_LEN + 1];
int nmsg = 0;
pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;

void *client_thread(void *arg) {
    // TODO: int fd = *(int *)arg; free(arg); bộ đệm dòng RIÊNG của luồng (biến cục bộ)
    // TODO: POST <text> / GET <id> / COUNT / LAST <k> / QUIT; thao tác trên msgs/nmsg trong vùng khóa
    // TODO: close(fd) khi xong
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
