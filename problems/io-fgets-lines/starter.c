#include <stdio.h>
#include <string.h>

int main(void) {
    char buf[16];  // TODO: đủ lớn cho dòng dài nhất + '\n' + '\0'
    int i = 0;
    while (fgets(buf, sizeof buf, stdin)) {
        // TODO: bỏ '\n', đếm số dòng, in "<i> <độ dài>: <nội dung>"
    }
    (void)i;
    return 0;
}
