// SAI có chủ đích: sprintf/strcat không kiểm tra kích thước nên dựng cả thông điệp rồi in, không bao giờ có 413.
#include <stdio.h>
#include <string.h>

int main(void) {
    char line[4096];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        static char big[8192];
        int k = 0, i = 0;
        char tmp[4096];
        strcpy(tmp, line);
        for (char *w = strtok(tmp, " "); w; w = strtok(NULL, " ")) k++;
        sprintf(big, "200 OK %d\n", k);
        strcpy(tmp, line);
        for (char *w = strtok(tmp, " "); w; w = strtok(NULL, " ")) {
            char one[128];
            sprintf(one, "%d. %s\n", ++i, w);
            strcat(big, one);
        }
        fputs(big, stdout);
    }
    return 0;
}
