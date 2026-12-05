// Lời giải mẫu: sscanf đọc 3 trường cộng một trường thử thứ tư; đúng 3 trường nghĩa là trả về 3.
#include <stdio.h>
#include <string.h>

int main(void) {
    char line[512];
    while (fgets(line, sizeof line, stdin)) {
        int id;
        char name[20], extra[2];
        double score;
        int r = sscanf(line, "%d %19s %lf %1s", &id, name, &score, extra);
        if (r == 3 && id >= 1 && id <= 99999999 && score >= 0 && score <= 10)
            printf("OK %s %.2f\n", name, score);
        else
            printf("ERR\n");
    }
    return 0;
}
