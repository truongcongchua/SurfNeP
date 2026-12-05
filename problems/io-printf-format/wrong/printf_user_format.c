// SAI có chủ đích: dùng tên làm chuỗi định dạng của sprintf, nên "%s%s" hay "%n" trong tên gây rác hoặc sập.
#include <stdio.h>
#include <string.h>

int main(void) {
    char line[256];
    int total_qty = 0;
    double total = 0;
    printf("%-10s|%5s|%8s\n", "Name", "Qty", "Amount");
    while (fgets(line, sizeof line, stdin)) {
        char name[64], shown[64];
        int qty;
        double price;
        if (sscanf(line, "%63s %d %lf", name, &qty, &price) != 3) continue;
        if (strlen(name) > 10) { strcpy(shown, name); strcpy(shown + 7, "..."); }
        else strcpy(shown, name);
        char cell[128];
        sprintf(cell, shown);
        double amount = qty * price;
        printf("%-10s|%5d|%8.2f\n", cell, qty, amount);
        total_qty += qty;
        total += amount;
    }
    printf("%-10s|%5d|%8.2f\n", "TOTAL", total_qty, total);
    return 0;
}
