// Lời giải mẫu: strcmp cho lệnh nguyên dòng, strncmp cho tiền tố, strstr/strrchr/strchr cho tìm kiếm.
#include <stdio.h>
#include <string.h>

static const char *T[] = {"apple", "banana", "grape", "apple pie", "pineapple", "cherry"};
#define NT 6

int main(void) {
    char line[512];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        if (strcmp(line, "QUIT") == 0) {
            puts("BYE");
            break;
        } else if (strcmp(line, "LIST") == 0) {
            printf("ITEMS");
            for (int i = 0; i < NT; i++) printf("%c%s", i ? ',' : ' ', T[i]);
            printf("\n");
        } else if (strncmp(line, "GET ", 4) == 0 && line[4]) {
            const char *s = line + 4;
            int idx = -1;
            for (int i = 0; i < NT; i++) {
                if (strcmp(T[i], s) == 0) {
                    idx = i;
                    break;
                }
            }
            if (idx >= 0) printf("FOUND %d\n", idx);
            else puts("MISSING");
        } else if (strncmp(line, "FIND ", 5) == 0 && line[5]) {
            const char *s = line + 5;
            int hits[NT], k = 0;
            for (int i = 0; i < NT; i++) {
                if (strstr(T[i], s)) hits[k++] = i;
            }
            if (k) {
                printf("MATCH");
                for (int j = 0; j < k; j++) printf(" %d", hits[j]);
                printf("\n");
            } else {
                puts("NOMATCH");
            }
        } else if (strncmp(line, "EXT ", 4) == 0 && line[4]) {
            const char *dot = strrchr(line + 4, '.');
            if (dot && dot[1]) printf("EXT %s\n", dot + 1);
            else puts("NOEXT");
        } else if (strncmp(line, "HOST ", 5) == 0 && line[5]) {
            const char *s = line + 5;
            const char *at = strchr(s, '@');
            if (at && at == strrchr(s, '@') && at != s && at[1])
                printf("USER %.*s HOST %s\n", (int)(at - s), s, at + 1);
            else
                puts("BAD");
        } else {
            puts("UNKNOWN");
        }
    }
    return 0;
}
