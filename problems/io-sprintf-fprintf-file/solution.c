// Lời giải mẫu: fprintf vào a.txt; sprintf + fwrite(đúng độ dài trả về) vào b.txt; đóng cả hai rồi mới đọc lại.
#include <stdio.h>
#include <string.h>

static long file_size(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    fclose(f);
    return n;
}

static int same_bytes(const char *p, const char *q) {
    FILE *f = fopen(p, "rb"), *g = fopen(q, "rb");
    int same = f && g;
    while (same) {
        int c = fgetc(f), d = fgetc(g);
        if (c != d) same = 0;
        if (c == EOF || d == EOF) break;
    }
    if (f) fclose(f);
    if (g) fclose(g);
    return same;
}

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
    fclose(a);
    fclose(b);
    printf("a.txt=%ld b.txt=%ld returned=%ld same=%s\n", file_size("a.txt"), file_size("b.txt"), returned,
           same_bytes("a.txt", "b.txt") ? "yes" : "no");
    printf("--- a.txt ---\n");
    FILE *f = fopen("a.txt", "r");
    if (f) {
        while (fgets(line, sizeof line, f)) fputs(line, stdout);
        fclose(f);
    }
    return 0;
}
