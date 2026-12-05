#include <ctype.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    char line[256];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        // TODO: strtol(line, &end, 10); kiểm tra end, *end, khoảng trắng đầu, phạm vi int
        puts("BAD");
    }
    return 0;
}
