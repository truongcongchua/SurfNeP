// Lời giải mẫu: sprintf dựng chuỗi (n1 không tính '\n'), fprintf(stdout) in ngay (n2 tính '\n'); tên luôn đi qua "%s".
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
        int n2 = fprintf(stdout, "%s (%d) %.1f\n", name, age, score);
        printf("sprintf=%d fprintf=%d buf=[%s]\n", n1, n2, buf);
    }
    return 0;
}
