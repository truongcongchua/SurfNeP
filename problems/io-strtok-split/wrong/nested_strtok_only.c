// SAI có chủ đích: strtok lồng nhau không có _r; chỉ bản ghi đầu tiên của mỗi dòng được in.
#include <stdio.h>
#include <string.h>

int main(void) {
    char line[1100];
    int ln = 0;
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        ln++;
        char orig[1100];
        strcpy(orig, line);
        int rec = 0;
        for (char *r = strtok(line, ";"); r; r = strtok(NULL, ";")) {
            rec++;
            printf("L%d R%d:", ln, rec);
            int n = 0;
            char *f[128];
            for (char *x = strtok(r, ","); x; x = strtok(NULL, ",")) f[n++] = x;
            printf(" %d", n);
            for (int i = 0; i < n; i++) printf(" [%s]", f[i]);
            printf("\n");
        }
        if (!rec) printf("L%d none\n", ln);
        printf("L%d src=%s\n", ln, orig);
    }
    return 0;
}
