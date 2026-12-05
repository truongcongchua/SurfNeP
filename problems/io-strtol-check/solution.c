// Lời giải mẫu: strtol + kiểm tra end, ký tự thừa, khoảng trắng đầu và phạm vi int.
#include <ctype.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    char line[256];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        char *end;
        long v = strtol(line, &end, 10);
        if (end == line || *end != 0 || isspace((unsigned char)line[0]) || v < INT_MIN || v > INT_MAX)
            puts("BAD");
        else
            printf("INT %ld\n", v);
    }
    return 0;
}
