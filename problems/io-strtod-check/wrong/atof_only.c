// SAI có chủ đích: dùng atof nên không phân biệt được "abc" với "0", và chấp nhận mọi đuôi rác.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    char line[256];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        printf("NUM %.6g\n", atof(line));
    }
    return 0;
}
