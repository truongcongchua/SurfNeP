// SAI có chủ đích: đọc lại tệp khi chưa fclose: dữ liệu fprintf còn nằm trong bộ đệm FILE nên kích thước báo thiếu.
#include <stdio.h>
#include <string.h>

int main(void) {
    FILE *a = fopen("a.txt", "w");
    FILE *b = fopen("b.txt", "w");
    if (!a || !b) return 1;
    char line[512];
    int i = 0;
    long returned = 0;
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        i++;
        char rec[96];
        int ra = fprintf(a, "%03d|%s\n", i, line);
        int rb = sprintf(rec, "%03d|%s\n", i, line);
        fwrite(rec, 1, (size_t)rb, b);
        returned += ra;
        printf("%d: fprintf=%d sprintf=%d\n", i, ra, rb);
    }
    FILE *f = fopen("a.txt", "rb");
    fseek(f, 0, SEEK_END);
    long sa = ftell(f);
    fclose(f);
    f = fopen("b.txt", "rb");
    fseek(f, 0, SEEK_END);
    long sb = ftell(f);
    fclose(f);
    printf("a.txt=%ld b.txt=%ld returned=%ld same=%s\n", sa, sb, returned, sa == sb ? "yes" : "no");
    printf("--- a.txt ---\n");
    fclose(a);
    fclose(b);
    f = fopen("a.txt", "r");
    while (fgets(line, sizeof line, f)) fputs(line, stdout);
    fclose(f);
    return 0;
}
