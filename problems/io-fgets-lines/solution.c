// Lời giải mẫu: fgets với bộ đệm đủ lớn, bỏ '\n' bằng strcspn rồi mới đo độ dài.
#include <stdio.h>
#include <string.h>

int main(void) {
    char buf[1100];
    int i = 0;
    while (fgets(buf, sizeof buf, stdin)) {
        buf[strcspn(buf, "\n")] = 0;
        i++;
        printf("%d %zu: %s\n", i, strlen(buf), buf);
    }
    return 0;
}
