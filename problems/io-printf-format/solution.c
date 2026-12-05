// Lời giải mẫu: snprintf dựng tên rút gọn, printf với độ rộng/căn lề; chuỗi người dùng luôn đi qua "%s".
#include <stdio.h>
#include <string.h>

int main(void) {
    char line[256];
    int total_qty = 0;
    double total = 0;
    printf("%-10s|%5s|%8s\n", "Name", "Qty", "Amount");
    while (fgets(line, sizeof line, stdin)) {
        char name[64], shown[16];
        int qty;
        double price;
        if (sscanf(line, "%63s %d %lf", name, &qty, &price) != 3) continue;
        if (strlen(name) > 10)
            snprintf(shown, sizeof shown, "%.7s...", name);
        else
            snprintf(shown, sizeof shown, "%s", name);
        double amount = qty * price;
        printf("%-10s|%5d|%8.2f\n", shown, qty, amount);
        total_qty += qty;
        total += amount;
    }
    printf("%-10s|%5d|%8.2f\n", "TOTAL", total_qty, total);
    return 0;
}
