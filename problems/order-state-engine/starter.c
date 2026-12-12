#include <stdio.h>
#include <string.h>

int main(void) {
    char line[8192];
    // TODO: mảng đơn hàng (chủ, số tiền, trạng thái); đếm số đơn
    while (fgets(line, sizeof line, stdin)) {
        // TODO: bỏ '\n' rồi bỏ đúng một '\r' cuối dòng
        // TODO: tách thành các thành phần (strtok_r): <ai> <lệnh> [tham số...]
        // TODO: kiểm tra <ai>, rồi ORDER / STATUS / LIST / CANCEL / CONFIRM
        //       theo thứ tự 400 -> 401 FORBIDDEN -> 409 NOT_FOUND -> NOT_YOUR_ORDER -> AMOUNT_MISMATCH -> ALREADY_FINAL
    }
    return 0;
}
