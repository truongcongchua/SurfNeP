// TODO: tự #include các thư viện cần dùng (gợi ý: arpa/inet, stdio, stdlib, string, sys/socket, unistd, pthread)

void *client_thread(void *arg) {
    // TODO: int fd = *(int *)arg; free(arg);
    //       biến CỤC BỘ: bộ đệm dòng, sum (long long), cnt; gửi "READY\n"
    //       vòng recv -> tách dòng -> xử lý lệnh -> phản hồi; khi xong close(fd)
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 2) {
        printf("Usage: %s <port>\n", argv[0]);
        return 1;
    }
    // TODO: socket -> bind -> listen
    // TODO: vòng accept: malloc một int chứa fd, pthread_create(..., client_thread, p), pthread_detach
    return 0;
}
