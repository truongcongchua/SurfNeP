// SAI có chủ đích: nhận lệnh bằng strstr ở bất kỳ đâu trong dòng nên "xQUIT", "GETAWAY" cũng được chấp nhận.
#include <stdio.h>
#include <string.h>

int main(void) {
    char line[512];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        if (strstr(line, "QUIT")) { puts("BYE"); break; }
        else if (strstr(line, "LIST")) puts("ITEMS apple,banana,grape,apple pie,pineapple,cherry");
        else if (strstr(line, "GET")) puts("MISSING");
        else puts("UNKNOWN");
    }
    return 0;
}
