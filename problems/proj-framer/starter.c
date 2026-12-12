#include <assert.h>
#include <string.h>

#include "framer.h"

// Không viết main(): bộ chấm có main riêng gọi các hàm này.
// framer.h (có sẵn) định nghĩa framer_t: buffer, buffered_length, is_discarding_long_line, strip_cr.

void framer_init(framer_t *framer, bool strip_cr) {
    // TODO: bộ đệm rỗng, không đang bỏ dòng dài, nhớ strip_cr
    (void)framer; (void)strip_cr;
}

size_t framer_free_size(const framer_t *framer) {
    // TODO: số byte còn trống trong buffer
    (void)framer;
    return 0;
}

status_t framer_feed(framer_t *framer, const char *data, size_t data_size) {
    // TODO: nối data vào cuối bộ đệm; data_size > framer_free_size() -> STATUS_TRUNCATED (không nhận gì)
    (void)framer; (void)data; (void)data_size;
    return STATUS_TRUNCATED;
}

framer_result_t framer_next_line(framer_t *framer, char *line, size_t line_size, size_t *line_length) {
    // TODO: xem statement.md
    (void)framer; (void)line; (void)line_size; (void)line_length;
    return FRAMER_NEED_MORE_DATA;
}
