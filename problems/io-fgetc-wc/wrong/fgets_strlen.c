// SAI có chủ đích: đọc bằng fgets + strlen nên hỏng ở byte 0x00 (và dòng dài hơn bộ đệm bị tính thành hai dòng).
#include <stdio.h>
#include <string.h>

int main(void) {
    char buf[256];
    long bytes = 0, lines = 0, words = 0;
    while (fgets(buf, sizeof buf, stdin)) {
        size_t n = strlen(buf);
        bytes += (long)n;
        if (n && buf[n - 1] == '\n') lines++;
        int in_word = 0;
        for (size_t i = 0; i < n; i++) {
            if (buf[i] == ' ' || buf[i] == '\t' || buf[i] == '\n' || buf[i] == '\r') in_word = 0;
            else if (!in_word) { in_word = 1; words++; }
        }
    }
    printf("%ld %ld %ld\n", bytes, lines, words);
    return 0;
}
