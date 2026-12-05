// Lời giải mẫu: sao chép dòng rồi tách bằng strtok_r (hai vòng lồng nhau, mỗi vòng một saveptr riêng).
#include <stdio.h>
#include <string.h>

int main(void) {
    char line[1100], work[1100];
    int ln = 0;
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        ln++;
        strcpy(work, line);
        char *save1;
        int rec = 0;
        for (char *r = strtok_r(work, ";", &save1); r; r = strtok_r(NULL, ";", &save1)) {
            rec++;
            char *save2, *fields[128];
            int n = 0;
            for (char *f = strtok_r(r, ",", &save2); f; f = strtok_r(NULL, ",", &save2)) {
                if (n < 128) fields[n++] = f;
            }
            printf("L%d R%d: %d", ln, rec, n);
            for (int i = 0; i < n; i++) printf(" [%s]", fields[i]);
            printf("\n");
        }
        if (rec == 0) printf("L%d none\n", ln);
        printf("L%d src=%s\n", ln, line);
    }
    return 0;
}
