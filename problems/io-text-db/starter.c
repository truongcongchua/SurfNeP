#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// Không viết main(): bộ chấm có main riêng gọi hàm này.
int db_run(const char *path, FILE *in, FILE *out) {
    // TODO 1: nạp path vào mảng (fgets + sscanf), đóng tệp NGAY
    // TODO 2: đọc lệnh từ in bằng fgets; phản hồi bằng fprintf(out, ...)
    // TODO 3: fopen(path, "w"), ghi lại toàn bộ, fclose; trả số tài khoản
    (void)path; (void)in; (void)out;
    return -1;
}
