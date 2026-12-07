// SAI có chủ đích: cho rằng fprintf và sprintf trả cùng một giá trị (quên '\n' được tính).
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
        fprintf(stdout, "%s (%d) %.1f\n", name, age, score);
        printf("sprintf=%d fprintf=%d buf=[%s]\n", n1, n1, buf);
    }
    return 0;
}
