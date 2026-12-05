// Lời giải mẫu: fgetc trả int; đếm byte, '\n', và số lần chuyển từ khoảng trắng sang chữ.
#include <stdio.h>

int main(void) {
    long bytes = 0, lines = 0, words = 0;
    int c, in_word = 0;
    while ((c = fgetc(stdin)) != EOF) {
        bytes++;
        if (c == '\n') lines++;
        if (c == ' ' || c == '\t' || c == '\n' || c == '\r') {
            in_word = 0;
        } else if (!in_word) {
            in_word = 1;
            words++;
        }
    }
    printf("%ld %ld %ld\n", bytes, lines, words);
    return 0;
}
