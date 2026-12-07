#include <float.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    char line[256];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        // TODO: chỉ cho phép ký tự "0123456789+-.eE" (strspn), rồi strtod(line, &end);
        //       kiểm tra end != line, *end == 0, và không tràn trên (so với DBL_MAX)
        puts("BAD");
    }
    return 0;
}
