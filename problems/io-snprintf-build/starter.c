#include <stdio.h>
#include <string.h>

#define CAP 128

int main(void) {
    char line[4096];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        char buf[CAP];
        size_t len = 0;
        // TODO: dựng "200 OK <k>\n" rồi "<i>. <từ>\n" bằng snprintf, cộng dồn len, KHÔNG ghi khi len >= CAP
        // TODO: len < CAP thì fputs(buf, stdout), ngược lại in "413 TOO LARGE <len>"
        (void)buf; (void)len;
    }
    return 0;
}
