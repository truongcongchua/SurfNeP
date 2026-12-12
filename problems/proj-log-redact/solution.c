#include <ctype.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <time.h>
#include "log.h"

// Một dòng của bảng che: lệnh nào, yêu cầu hay phản hồi, trường số mấy (đếm từ 0, tên lệnh là 0).
// Khớp với bảng ở docs/protocol.md mục 11. BOOK có vị trí tính theo hành khách nên xử lý riêng.
typedef struct {
    const char *command;
    bool is_response;
    size_t field_index;
} redact_rule_t;

static const redact_rule_t REDACT_RULES[] = {
    { "REGISTER", false, 4 },   // password
    { "LOGIN",    false, 3 },   // password
    { "RESUME",   false, 2 },   // token
    { "LOGIN",    true,  7 },   // token
    { "RESUME",   true,  7 },   // token
    { "PAY",      true,  4 },   // link thanh toán VNPAY
    { "TICKET",   true,  7 }    // số giấy tờ
};

// BOOK|<id>|<hạng>|<email>|<flight đi>|<flight về>|<n>| rồi n nhóm 5 trường hành khách.
// Số giấy tờ là trường thứ 3 của nhóm, nên hành khách thứ k (đếm từ 0) ở trường 9 + 5k.
#define BOOK_FIRST_DOCUMENT_INDEX 9
#define BOOK_PASSENGER_FIELD_COUNT 5


void log_extract_command(const char *line, char *out, size_t out_size) {
    size_t length = 0;
    size_t position = 0;
    while (line[position] != '\0' && line[position] != '|' && length + 1 < out_size) {
        char c = line[position];
        // Server giải %XX trong tên lệnh (codec_split), nên "LOG%49N" chạy như LOGIN.
        // Giải mã cả ở đây để không lọt khỏi bảng che chỉ vì viết bằng %XX.
        // isxdigit dừng ngay khi gặp '\0', nên không đọc quá cuối chuỗi.
        if (c == '%' && isxdigit((unsigned char)line[position + 1]) && isxdigit((unsigned char)line[position + 2])) {
            char hex[3] = { line[position + 1], line[position + 2], '\0' };
            long value = strtol(hex, NULL, 16);
            if (value == 0) break;   // %00: dừng, giữ phần đã đọc (xem glossary: tiêm byte rỗng)
            c = (char)value;
            position += 2;
        }
        out[length] = c;
        length++;
        position++;
    }
    out[length] = '\0';
}

// Phản hồi thành công có dạng RES|<id>|100|...; chỉ phản hồi này mang dữ liệu cần che.
static bool is_ok_response(const char *line) {
    const char *first_separator = strchr(line, '|');
    if (first_separator == NULL) return false;
    const char *second_separator = strchr(first_separator + 1, '|');
    if (second_separator == NULL) return false;

    // strncmp khớp 3 ký tự thì second_separator[4] vẫn nằm trong chuỗi (có thể là '\0')
    if (strncmp(second_separator + 1, "100", 3) != 0) return false;
    return second_separator[4] == '|' || second_separator[4] == '\0';
}

static bool is_sensitive_field(const char *command, bool is_response, bool is_ok_response_line, size_t index) {
    if (is_response && !is_ok_response_line) return false;

    if (!is_response && strcasecmp(command, "BOOK") == 0) {
        return index >= BOOK_FIRST_DOCUMENT_INDEX
            && (index - BOOK_FIRST_DOCUMENT_INDEX) % BOOK_PASSENGER_FIELD_COUNT == 0;
    }

    for (size_t i = 0; i < sizeof(REDACT_RULES) / sizeof(REDACT_RULES[0]); i++) {
        const redact_rule_t *rule = &REDACT_RULES[i];
        if (rule->is_response == is_response && rule->field_index == index
            && strcasecmp(rule->command, command) == 0) {
            return true;
        }
    }
    return false;
}

// Nối text_length byte vào out. Trả false nếu không còn chỗ (kể cả '\0').
static bool append_text(char *out, size_t out_size, size_t *length, const char *text, size_t text_length) {
    if (*length + text_length >= out_size) return false;
    memcpy(out + *length, text, text_length);
    *length += text_length;
    out[*length] = '\0';
    return true;
}

void log_redact(const char *command, bool is_response, const char *line, char *out, size_t out_size) {
    out[0] = '\0';
    bool is_ok = is_response && is_ok_response(line);

    size_t length = 0;
    size_t index = 0;
    const char *field = line;
    while (1) {
        const char *separator = strchr(field, '|');
        size_t field_length = 0;
        if (separator == NULL) {
            field_length = strlen(field);
        }
        else {
            field_length = (size_t)(separator - field);
        }

        // Trường rỗng không chứa bí mật, giữ nguyên để thấy được trường đó bị bỏ trống
        bool mask = field_length > 0 && is_sensitive_field(command, is_response, is_ok, index);
        bool fit = true;
        if (mask) {
            fit = append_text(out, out_size, &length, "***", 3);
        }
        else {
            fit = append_text(out, out_size, &length, field, field_length);
        }
        if (!fit) {
            // Không đủ chỗ: bỏ cả phần dữ liệu thay vì ghi dở có thể còn bí mật
            snprintf(out, out_size, "%s|***", command);
            return;
        }

        if (separator == NULL) break;
        if (!append_text(out, out_size, &length, "|", 1)) {
            snprintf(out, out_size, "%s|***", command);
            return;
        }
        field = separator + 1;
        index++;
    }
}

