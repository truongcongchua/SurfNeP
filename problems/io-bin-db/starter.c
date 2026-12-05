#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "bindb.h"

// Không viết main(): bộ chấm có main riêng gọi hàm này.
int bindb_run(const char *path, FILE *in, FILE *out) {
    // TODO: fopen(path, "r+b"), nếu NULL thì fopen(path, "w+b"); vẫn NULL thì return -1
    // TODO: vòng lặp fgets(in); tách lệnh; thao tác trực tiếp trên tệp bằng fread/fwrite/fseek
    // TODO: COMPACT: ghi các hàng sống sang "<path>.tmp", fclose cả hai, rename, mở lại tệp
    // TODO: đếm hàng sống, fclose, trả về
    (void)path; (void)in; (void)out;
    return -1;
}
