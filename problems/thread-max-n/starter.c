// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, string, unistd, arpa/inet, sys/socket, pthread)

#define BUF_SIZE 4096

int limit;
int active = 0;                                   // dùng chung giữa các luồng
pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER; // bảo vệ active

void *client_thread(void *arg) {
    // TODO: int fd = *(int *)arg; free(arg); gửi "WELCOME\n"
    // TODO: vòng recv + ghép dòng; QUIT -> BYE; COUNT -> COUNT <active>; dòng khác -> ECHO <dòng>
    // TODO: khi xong: khóa mutex, active--, mở khóa; rồi close(fd)
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <port> <N>\n", argv[0]);
        return 1;
    }
    limit = atoi(argv[2]);
    // TODO: socket -> bind -> listen
    // TODO: vòng accept: khóa mutex; còn chỗ (active < limit) thì active++; mở khóa
    //       hết chỗ: gửi "FULL\n", close, continue; còn chỗ: malloc ô int, pthread_create, pthread_detach
    return 0;
}
