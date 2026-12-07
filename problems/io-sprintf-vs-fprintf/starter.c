#include <stdio.h>
#include <string.h>

int main(void) {
    char line[512];
    while (fgets(line, sizeof line, stdin)) {
        char name[32];
        int age;
        double score;
        // TODO: sscanf "%31s %d %lf"; không đọc đủ 3 trường (dòng trống...) thì bỏ qua
        char buf[128];
        // TODO 1: n1 = sprintf(buf, "<tên> (<tuổi>) <điểm %.1f>")   (không có '\n')
        // TODO 2: n2 = fprintf(stdout, cùng nội dung + "\n")
        // TODO 3: printf("sprintf=%d fprintf=%d buf=[%s]\n", n1, n2, buf)
        (void)name; (void)age; (void)score; (void)buf;
    }
    return 0;
}
