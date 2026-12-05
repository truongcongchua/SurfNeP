// SAI có chủ đích: dùng atoi nên không phân biệt "0" với rác, và "12abc" thành 12.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    char line[256];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        int v = atoi(line);
        if (v == 0 && line[0] != '0') puts("BAD");
        else printf("INT %d\n", v);
    }
    return 0;
}
