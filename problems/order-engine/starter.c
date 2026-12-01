#include <stdio.h>
#include <string.h>

int main(void) {
    char line[8192];
    // TODO: dữ liệu sản phẩm (mã, tên, đơn giá, tồn kho) khai báo trực tiếp; cờ "đã đăng nhập"
    puts("200 OK");
    while (fgets(line, sizeof line, stdin)) {
        // TODO: bỏ '\n' rồi bỏ đúng một '\r' cuối dòng
        // TODO: tách thành các thành phần (strtok_r), đếm số thành phần
        // TODO: LOGIN / LIST / ORDER / QUIT; kiểm tra theo thứ tự 400 -> 401 -> 404 -> 409
    }
    return 0;
}
