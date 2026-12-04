// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, string, unistd, arpa/inet, sys/socket, sys/select)

#define MAX_CLIENTS 512
#define BUF_SIZE 4096

// Mỗi client có bộ đệm RIÊNG: phần dòng dở dang của client này không được lẫn với client khác.
typedef struct {
    int fd;
    char buf[BUF_SIZE];
    size_t len;   // số byte đang giữ trong buf
} Client;

int main(int argc, char *argv[]) {
    if (argc != 2) {
        printf("Usage: %s <port>\n", argv[0]);
        return 1;
    }
    // TODO: socket -> setsockopt(SO_REUSEADDR) -> bind -> listen(.., 64)
    Client clients[MAX_CLIENTS];
    int number_of_clients = 0;
    while (1) {
        // TODO: FD_ZERO, FD_SET listener và mọi client, tính max_fd; select(max_fd + 1, ...)
        // TODO: FD_ISSET(listener) -> accept, thêm Client mới với len = 0
        // TODO: client có dữ liệu: recv vào buf + len (không phải vào đầu buf!), len += n
        //       n <= 0 -> close và xoá khỏi mảng
        // TODO: lặp: tìm '\n' trong buf (memchr), có -> tính độ dài dòng (bỏ một '\r' cuối), gửi "LEN <n>\n"
        // TODO: dồn phần còn lại (dòng dở dang) lên đầu buf bằng memmove, cập nhật len
    }
    return 0;
}
