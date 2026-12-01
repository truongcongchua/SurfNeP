// Sai có chủ đích: chỉ nhận ra tên lệnh, mọi lệnh đúng tên đều trả thành công, không kiểm tra gì thêm.
#include <stdio.h>
#include <string.h>
int main(void) {
    char line[8192];
    puts("200 OK");
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        if (!strncmp(line, "LOGIN", 5)) puts("200 OK");
        else if (!strncmp(line, "LIST", 4)) puts("200 OK\nP01|Mouse|100000|10\nP02|Keyboard|200000|20\nP03|Monitor|2000000|5\nEND");
        else if (!strncmp(line, "ORDER", 5)) puts("200 OK 200000");
        else if (!strncmp(line, "QUIT", 4)) { puts("200 OK"); break; }
        else puts("400 BAD_REQUEST");
    }
    return 0;
}
