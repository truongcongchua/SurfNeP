// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, string, unistd, arpa/inet, sys/socket, pthread)

int listener;   // socket lắng nghe, dùng chung: mọi luồng cùng gọi accept() trên nó

void *worker(void *arg) {
    // TODO: int idx = *(int *)arg; free(arg);      // số thứ tự 1..K của luồng này
    // TODO: vòng lặp vô hạn:
    //         fd = accept(listener, NULL, NULL); lỗi thì continue
    //         gửi "WELCOME <idx>\n"
    //         vòng recv/send: gửi trả nguyên vẹn mọi byte nhận được, cho tới khi recv <= 0
    //         close(fd)   // rồi quay lại accept cho client kế tiếp
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <port> <K>\n", argv[0]);
        return 1;
    }
    int k = atoi(argv[2]);
    // TODO: socket -> bind -> listen(listener, 64)   (CHƯA accept ở luồng chính)
    // TODO: tạo ĐÚNG k luồng: mỗi luồng nhận một ô int malloc chứa số thứ tự 1..k
    // TODO: luồng chính pthread_join các luồng (chờ mãi) để chương trình không thoát
    return 0;
}
