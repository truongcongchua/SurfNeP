#include <stdio.h>
#include <string.h>

int main(void) {
    char line[1100];
    int ln = 0;
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        ln++;
        // TODO: sao chép line sang bản làm việc, tách bản ghi (;) rồi trường (,) bằng strtok_r
        // TODO: in "L<ln> R<r>: <n> [f1] [f2]..." hoặc "L<ln> none", rồi "L<ln> src=<line>"
        printf("L%d src=%s\n", ln, line);
    }
    return 0;
}
