// Lời giải mẫu: add() cộng dồn độ dài (snprintf luôn trả độ dài đáng lẽ ghi) và chỉ ghi khi còn chỗ.
#include <stdarg.h>
#include <stdio.h>
#include <string.h>

#define CAP 128

static void add(char *buf, size_t *len, const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    size_t room = *len < CAP ? CAP - *len : 0;
    int n = vsnprintf(room ? buf + *len : NULL, room, fmt, ap);
    va_end(ap);
    *len += (size_t)n;
}

int main(void) {
    char line[4096], tmp[4096];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        char buf[CAP];
        size_t len = 0;
        int k = 0, i = 0;
        strcpy(tmp, line);
        for (char *w = strtok(tmp, " "); w; w = strtok(NULL, " ")) k++;
        add(buf, &len, "200 OK %d\n", k);
        strcpy(tmp, line);
        for (char *w = strtok(tmp, " "); w; w = strtok(NULL, " ")) {
            i++;
            add(buf, &len, "%d. %s\n", i, w);
        }
        if (len < CAP)
            fputs(buf, stdout);
        else
            printf("413 TOO LARGE %zu\n", len);
    }
    return 0;
}
