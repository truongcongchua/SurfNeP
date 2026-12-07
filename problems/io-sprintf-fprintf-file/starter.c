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
        // TODO 1: ra = fprintf(a, "%03d|%s\n", i, line);   (line đi qua "%s", không làm định dạng)
        // TODO 2: rb = sprintf(rec, cùng định dạng); fwrite(rec, 1, rb, b);
        // TODO 3: printf("%d: fprintf=%d sprintf=%d\n", i, ra, rb); cộng ra vào returned
        (void)rec; (void)returned;
    }
    // TODO 4: ĐÓNG a và b trước khi đọc lại
    // TODO 5: mở lại "rb", fseek/ftell lấy kích thước, so sánh từng byte, in dòng a.txt=... b.txt=... returned=... same=...
    // TODO 6: in "--- a.txt ---" rồi nội dung a.txt (fgets + fputs)
    return 0;
}
