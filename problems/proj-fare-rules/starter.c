#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// Đọc từng dòng CANCEL ... / CHANGE ... từ stdin, in một dòng kết quả cho mỗi dòng vào (xem đề).
int main(void) {
    char line[512];
    while (fgets(line, sizeof(line), stdin) != NULL) {
        // TODO: tách trường (sscanf), kiểm tra khuôn -> "ERR 200", áp quy tắc, in "OK ..." hoặc "ERR <mã>"
        puts("ERR 200");
    }
    return 0;
}
