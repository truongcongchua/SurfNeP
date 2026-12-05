#include <stdio.h>
#include <string.h>

int main(void) {
    char line[512];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        // TODO: strncmp để nhận ra lệnh, rồi sscanf trên phần còn lại
        // TODO: SEARCH (%[^|]), LOGIN (%[^ ] và %n), PRICE (%lld); mọi thứ khác: ERR
        puts("ERR");
    }
    return 0;
}
