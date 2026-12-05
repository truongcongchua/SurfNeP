// SAI có chủ đích: strtok + atoi/atof không kiểm tra gì: "12abc" thành 12, thiếu trường vẫn đọc.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    char line[512];
    while (fgets(line, sizeof line, stdin)) {
        char *a = strtok(line, " \r\n");
        char *b = strtok(NULL, " \r\n");
        char *c = strtok(NULL, " \r\n");
        if (!a || !b || !c) { printf("ERR\n"); continue; }
        int id = atoi(a);
        double s = atof(c);
        if (id >= 1 && s >= 0 && s <= 10 && strlen(b) <= 19) printf("OK %s %.2f\n", b, s);
        else printf("ERR\n");
    }
    return 0;
}
