// TODO: tự #include các thư viện cần dùng (gợi ý: arpa/inet, stdio, stdlib, string, sys/select hoặc pthread, sys/socket, unistd)

int main(int argc, char *argv[]) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s <port>\n", argv[0]);
        return 1;
    }
    // Dữ liệu sản phẩm khai báo thẳng trong chương trình (mã, tên, đơn giá, tồn kho).
    // Tự chọn kỹ thuật (select / pthread + mutex): tối đa 32 client cùng lúc, kho dùng chung, đăng nhập riêng mỗi kết nối.
    // Gợi ý: làm trước bài order-engine để có sẵn hàm xử lý một dòng lệnh.
    return 0;
}
