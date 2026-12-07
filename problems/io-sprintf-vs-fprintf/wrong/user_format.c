// SAI có chủ đích: dùng chuỗi đã dựng làm định dạng (fprintf(stdout, buf)) nên tên chứa % bị hiểu là định dạng.
#include <stdio.h>
#include <string.h>

int main(void) {
    char line[512];
    while (fgets(line, sizeof line, stdin)) {
        char name[32];
        int age;
        double score;
        if (sscanf(line, "%31s %d %lf", name, &age, &score) != 3) continue;
        char buf[128];
        int n1 = sprintf(buf, "%s (%d) %.1f", name, age, score);
        int n2 = fprintf(stdout, buf) + fprintf(stdout, "\n");
        printf("sprintf=%d fprintf=%d buf=[%s]\n", n1, n2, buf);
    }
    return 0;
}
