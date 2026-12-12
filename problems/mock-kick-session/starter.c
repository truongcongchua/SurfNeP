// TODO: tự #include các thư viện cần dùng (gợi ý: arpa/inet, stdio, stdlib, string, sys/select hoặc pthread, sys/socket, unistd)

int main(int argc, char *argv[]) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s <port>\n", argv[0]);
        return 1;
    }
    // Danh sách user01..user32 (mật khẩu 123456) khai báo thẳng trong chương trình.
    // Tối đa 32 client cùng lúc. Mỗi tài khoản có đúng MỘT phiên: lưu "kết nối nào đang giữ tài khoản này".
    // LOGIN tài khoản đang có chủ ở kết nối khác: gửi "409 CONFLICT KICKED" cho kết nối cũ rồi đóng nó
    // (đóng kết nối cũ KHÔNG được gỡ phiên của kết nối mới!); kết nối mới nhận "200 OK".
    // SAY <nội dung>: gửi "200 OK MSG <user> <nội dung>" cho mọi kết nối KHÁC đang đăng nhập, trả "200 OK <số người nhận>" cho người gửi.
    // Dùng pthread thì việc đẩy kết nối cũ và gửi cho kết nối khác phải nằm trong vùng khoá, và mỗi lần send tới một socket phải tuần tự.
    return 0;
}
