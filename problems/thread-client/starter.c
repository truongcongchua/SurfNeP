// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, string, unistd, arpa/inet, sys/socket, pthread)

int sock;   // socket dùng chung của hai luồng (biến toàn cục)

void *recv_thread(void *arg) {
    // TODO: vòng lặp: recv(sock, ...) -> fwrite ra stdout + fflush
    //       recv <= 0 (server đóng hoặc bị reset): gọi exit(0) để kết thúc CẢ tiến trình,
    //       kể cả luồng chính đang chờ bàn phím
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        printf("Usage: %s <ip> <port>\n", argv[0]);
        return 1;
    }
    // TODO: socket, inet_addr, connect như tcp_client.c (lỗi -> perror + thoát mã khác 0)
    // TODO: pthread_create luồng recv_thread (rồi pthread_detach)
    // TODO: luồng chính: vòng read(STDIN_FILENO, ...) -> send đúng số byte đọc được;
    //       read trả 0 (EOF) thì thoát vòng, close(sock), return 0
    return 0;
}
