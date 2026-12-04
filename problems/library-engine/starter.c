#include <stdio.h>
#include <string.h>

int main(void) {
    char line[8192];
    // TODO: 6 cuốn sách (mã, tên, số bản); với mỗi bạn đọc sv01..sv32: danh sách mã sách đang mượn theo thứ tự mượn (tối đa 3)
    puts("200 OK");
    while (fgets(line, sizeof line, stdin)) {
        // TODO: bỏ '\n' rồi bỏ đúng một '\r' cuối dòng
        // TODO: tách thành các thành phần (strtok_r), đếm số thành phần
        // TODO: LOGIN / SEARCH / BORROW / RETURN / MYBOOKS / QUIT
    }
    return 0;
}
