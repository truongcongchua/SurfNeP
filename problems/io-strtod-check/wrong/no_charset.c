// SAI có chủ đích: tin hoàn toàn vào end của strtod, nên nhận hex, inf, nan và khoảng trắng đầu.
#include <float.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    char line[256];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        char *end;
        double v = strtod(line, &end);
        if (end == line || *end != 0)
            puts("BAD");
        else
            printf("NUM %.6g\n", v);
    }
    return 0;
}
