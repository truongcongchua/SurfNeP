#include <stdio.h>
#include <string.h>

int main(void) {
    char line[8192];
    // TODO: 5 tài khoản (số, PIN, số dư), lịch sử mỗi tài khoản tối đa 10 giao dịch gần nhất; tài khoản đang đăng nhập
    puts("200 OK");
    while (fgets(line, sizeof line, stdin)) {
        // TODO: bỏ '\n' rồi bỏ đúng một '\r' cuối dòng
        // TODO: tách thành các thành phần (strtok_r), đếm số thành phần
        // TODO: LOGIN / BALANCE / TRANSFER / HISTORY / QUIT; TRANSFER kiểm tra 400 -> 401 -> 404 -> 409 SAME -> 409 FUNDS
    }
    return 0;
}
