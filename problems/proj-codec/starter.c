#include <stdio.h>
#include <string.h>

#include "codec.h"
#include "size_limits.h"
#include "status.h"

// Không viết main(): bộ chấm có main riêng gọi các hàm này.

status_t codec_split(char *line, char *fields[], size_t max_fields, size_t *field_count) {
    // TODO: cắt theo '|' trước, giải mã %XX từng trường sau; %00 và % hỏng -> STATUS_BAD_SYNTAX; quá max_fields -> STATUS_WRONG_FIELD_COUNT
    (void)line; (void)fields; (void)max_fields; (void)field_count;
    return STATUS_BAD_SYNTAX;
}

status_t codec_escape(const char *field, char *out, size_t out_size) {
    // TODO: thoát '%', '|', byte < 0x20 và 0x7F thành %XX (hex hoa); không vừa out_size -> STATUS_TRUNCATED
    (void)field; (void)out; (void)out_size;
    return STATUS_TRUNCATED;
}

status_t codec_join(const char *const fields[], size_t field_count, char *out, size_t out_size, size_t *out_len) {
    // TODO: escape từng trường, nối bằng '|', thêm '\n'; dòng > MAX_LINE_SIZE byte hoặc không vừa out_size -> STATUS_LINE_TOO_LONG
    (void)fields; (void)field_count; (void)out; (void)out_size; (void)out_len;
    return STATUS_LINE_TOO_LONG;
}
