// SAI có chủ đích: dùng scanf("%s") nên mất dấu cách và coi mỗi từ là một dòng.
#include <stdio.h>
#include <string.h>

int main(void) {
    char buf[1100];
    int i = 0;
    while (scanf("%1099s", buf) == 1) {
        i++;
        printf("%d %zu: %s\n", i, strlen(buf), buf);
    }
    return 0;
}
