// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, string, unistd, arpa/inet, sys/socket)

#define MAX_BLOB 65536
#define MAX_NAMES 100

int main(int argc, char *argv[]) {
    if (argc != 2) {
        printf("Usage: %s <port>\n", argv[0]);
        return 1;
    }
    // TODO: khai báo kho dùng chung: mảng tối đa 100 phần tử {tên, con trỏ dữ liệu, độ dài}
    // TODO: socket -> bind -> listen; vòng lặp accept (như tcp_server.c)
    // TODO: mỗi client có một bộ đệm riêng (dài hơn 65536 byte), đặt lại rỗng khi sang client mới:
    //   - recv thêm vào bộ đệm tới khi có '\n'; cắt dòng lệnh, bỏ '\r' cuối, tách theo dấu cách
    //   - PUT <tên> <n>: kiểm tra cú pháp (sai -> 400 và đóng); lặp recv tới khi bộ đệm có đủ n byte SAU dòng lệnh
    //     (phần dư của lần recv trước chính là đầu khối dữ liệu); kho đầy với tên mới -> bỏ n byte, trả 409
    //   - GET <tên>: "200 <n>\n" + n byte, hoặc "404 NOT_FOUND\n"
    //   - QUIT: "200 BYE\n" rồi đóng; lệnh khác: "400 BAD_REQUEST\n" và đọc tiếp
    return 0;
}
