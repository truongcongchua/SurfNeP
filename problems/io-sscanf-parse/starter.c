#include <stdio.h>
#include <string.h>

int main(void) {
    char line[512];
    while (fgets(line, sizeof line, stdin)) {
        // TODO: dùng sscanf (nhớ giới hạn độ rộng %s) và kiểm tra GIÁ TRỊ TRẢ VỀ
        // TODO: in "OK <tên> <điểm %.2f>" hoặc "ERR" cho MỖI dòng
    }
    return 0;
}
