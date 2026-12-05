#include <stdio.h>
#include <string.h>

int main(void) {
    char line[256];
    int total_qty = 0;
    double total = 0;
    // TODO: in dòng tiêu đề bằng "%-10s|%5s|%8s"
    while (fgets(line, sizeof line, stdin)) {
        // TODO: sscanf tên, số lượng, đơn giá (bỏ qua dòng trống)
        // TODO: dựng tên hiển thị bằng snprintf, in "%-10s|%5d|%8.2f"
    }
    // TODO: in dòng TOTAL
    (void)total_qty; (void)total;
    return 0;
}
