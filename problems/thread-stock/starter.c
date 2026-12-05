// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, string, unistd, arpa/inet, sys/socket, pthread)

#define BUF_SIZE 4096

int stock;                                          // số vé còn lại, DÙNG CHUNG giữa mọi luồng
pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;   // bảo vệ stock

// Trả về số vé trong "BUY <k>" (1..4 chữ số, giá trị >= 1), hoặc -1 nếu không hợp lệ.
static int parse_qty(const char *s) {
    // TODO: kiểm tra từng ký tự là chữ số, độ dài 1..4, giá trị >= 1
    return -1;
}

// Mua k vé. Trả về 1 nếu bán được, 0 nếu hết (SOLDOUT). *left nhận số vé còn lại sau lệnh.
static int buy(int k, int *left) {
    // TODO: khóa mutex; nếu stock >= k thì usleep(1000) (giả lập hỏi cơ sở dữ liệu) rồi stock -= k;
    //       ghi *left = stock; mở khóa. Cả "kiểm tra" lẫn "trừ" phải nằm trong MỘT lần khóa.
    return 0;
}

void *client_thread(void *arg) {
    // TODO: int fd = *(int *)arg; free(arg); int mine = 0;   // mine là biến CỤC BỘ của luồng
    // TODO: vòng recv + ghép dòng; bỏ '\r' cuối dòng; trả lời BUY / LEFT / MINE / QUIT -> BYE / còn lại ERR
    // TODO: khi xong: close(fd)
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <port> <S>\n", argv[0]);
        return 1;
    }
    stock = atoi(argv[2]);
    // TODO: socket -> bind -> listen
    // TODO: vòng accept: malloc một ô int chứa fd, pthread_create, pthread_detach
    return 0;
}
