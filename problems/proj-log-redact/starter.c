#include <ctype.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>

#include "log.h"

// Không viết main(): bộ chấm có main riêng gọi hai hàm này. log.h (có sẵn) khai báo cả các hàm ghi file; bạn chỉ cần hai hàm dưới.

void log_extract_command(const char *line, char *out, size_t out_size) {
    // TODO: chép trường đầu (đến '|'), giải mã %XX; %00 thì dừng; không quá out_size - 1 ký tự
    (void)line;
    if (out_size > 0) out[0] = '\0';
}

void log_redact(const char *command, bool is_response, const char *line, char *out, size_t out_size) {
    // TODO: thay các trường nhạy cảm bằng "***" theo bảng trong statement.md; không đủ chỗ -> "<command>|***"
    (void)command; (void)is_response; (void)line;
    if (out_size > 0) out[0] = '\0';
}
