#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "vnpay.h"

// urlencode kiểu PHP (VNPAY dùng đúng kiểu này): chữ, số, '-', '_', '.' giữ nguyên; khoảng trắng thành '+'; byte khác thành %XX hoa.
int vnpay_urlencode(const char *in, char *out, size_t out_size) {
    size_t length = 0;
    if (out_size == 0) return VNPAY_TRUNCATED;
    for (; *in != '\0'; in++) {
        unsigned char c = (unsigned char)*in;
        bool plain = (c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || c == '-' || c == '_' || c == '.';
        size_t need = plain || c == ' ' ? 1 : 3;
        if (length + need >= out_size) return VNPAY_TRUNCATED;
        if (plain) out[length++] = (char)c;
        else if (c == ' ') out[length++] = '+';
        else {
            snprintf(out + length, 4, "%%%02X", c);
            length += 3;
        }
    }
    out[length] = '\0';
    return VNPAY_OK;
}

static void format_stamp(long unix_time, char *out) {
    time_t t = (time_t)(unix_time + 7 * 3600);   // giờ Việt Nam = UTC+7
    struct tm tm;
    gmtime_r(&t, &tm);
    strftime(out, 16, "%Y%m%d%H%M%S", &tm);
}

static void to_hex(const unsigned char *bytes, size_t n, char *out) {
    for (size_t i = 0; i < n; i++) snprintf(out + i * 2, 3, "%02x", bytes[i]);
}

typedef struct {
    const char *key;
    const char *value;
} param_t;

static int compare_params(const void *a, const void *b) {
    return strcmp(((const param_t *)a)->key, ((const param_t *)b)->key);
}

// Ghép "k=urlencode(v)&..." theo thứ tự khóa tăng dần, bỏ giá trị rỗng. Trả chuỗi malloc.
static char *signing_data(param_t *params, size_t count) {
    qsort(params, count, sizeof(param_t), compare_params);
    size_t capacity = 16;
    for (size_t i = 0; i < count; i++) capacity += strlen(params[i].key) + strlen(params[i].value) * 3 + 4;
    char *data = malloc(capacity);
    if (data == NULL) return NULL;
    size_t used = 0;
    data[0] = '\0';
    for (size_t i = 0; i < count; i++) {
        if (params[i].value[0] == '\0') continue;
        if (used > 0) data[used++] = '&';
        used += (size_t)snprintf(data + used, capacity - used, "%s=", params[i].key);
        char *encoded = data + used;
        vnpay_urlencode(params[i].value, encoded, capacity - used);
        used += strlen(encoded);
    }
    return data;
}

int vnpay_build_url(const vnpay_config_t *cfg, long order_id, long amount, const char *order_info, const char *client_ip, long created_at,
                    char *out, size_t out_size) {
    if (order_id < 1 || amount < 1 || amount > 9999999999L) return VNPAY_INVALID_VALUE;
    char amount_text[32], created[16], expires[16], txn_ref[48];
    snprintf(amount_text, sizeof(amount_text), "%ld", amount * 100);
    format_stamp(created_at, created);
    format_stamp(created_at + cfg->hold_seconds, expires);
    snprintf(txn_ref, sizeof(txn_ref), "%ld-%ld", order_id, created_at);
    param_t params[] = {
        { "vnp_Amount", amount_text }, { "vnp_Command", "pay" }, { "vnp_CreateDate", created }, { "vnp_CurrCode", "VND" },
        { "vnp_ExpireDate", expires }, { "vnp_IpAddr", client_ip }, { "vnp_Locale", "vn" }, { "vnp_OrderInfo", order_info },
        { "vnp_OrderType", "other" }, { "vnp_ReturnUrl", cfg->return_url }, { "vnp_TmnCode", cfg->tmn_code }, { "vnp_TxnRef", txn_ref },
        { "vnp_Version", "2.1.0" },
    };
    char *data = signing_data(params, sizeof(params) / sizeof(params[0]));
    if (data == NULL) return VNPAY_TRUNCATED;
    unsigned char mac[64];
    char hex[129];
    hmac_sha512((const unsigned char *)cfg->secret, strlen(cfg->secret), (const unsigned char *)data, strlen(data), mac);
    to_hex(mac, 64, hex);
    size_t needed = strlen(cfg->pay_url) + 1 + strlen(data) + strlen("&vnp_SecureHash=") + 128 + 1;
    int status = VNPAY_OK;
    if (needed > out_size) status = VNPAY_TRUNCATED;
    else snprintf(out, out_size, "%s?%s&vnp_SecureHash=%s", cfg->pay_url, data, hex);
    free(data);
    return status;
}

// Giải %XX và '+' ngay trong chuỗi; trả false nếu % hỏng hoặc ra byte 0.
static bool decode_query_value(char *s) {
    char *src = s, *dst = s;
    while (*src != '\0') {
        if (*src == '+') {
            *dst++ = ' ';
            src++;
        }
        else if (*src == '%') {
            if (!isxdigit((unsigned char)src[1]) || !isxdigit((unsigned char)src[2])) return false;
            char hex[3] = { src[1], src[2], '\0' };
            long v = strtol(hex, NULL, 16);
            if (v == 0) return false;
            *dst++ = (char)v;
            src += 3;
        }
        else {
            *dst++ = *src++;
        }
    }
    *dst = '\0';
    return true;
}

bool vnpay_verify(const char *secret, const char *query) {
    if (query[0] == '\0') return false;
    char *copy = strdup(query);
    if (copy == NULL) return false;
    size_t capacity = 8;
    for (const char *p = query; *p != '\0'; p++)
        if (*p == '&') capacity++;
    param_t *params = malloc(capacity * sizeof(param_t));
    size_t count = 0;
    bool ok = params != NULL;
    const char *hash = NULL;
    char *cursor = copy;
    while (ok) {
        char *amp = strchr(cursor, '&');
        if (amp != NULL) *amp = '\0';
        char *eq = strchr(cursor, '=');
        if (eq == NULL) {
            ok = false;
            break;
        }
        *eq = '\0';
        if (!decode_query_value(eq + 1)) {
            ok = false;
            break;
        }
        for (size_t i = 0; i < count; i++)
            if (strcmp(params[i].key, cursor) == 0) ok = false;   // khóa trùng: mập mờ nên từ chối
        params[count].key = cursor;
        params[count].value = eq + 1;
        count++;
        if (amp == NULL) break;
        cursor = amp + 1;
    }
    size_t kept = 0;
    for (size_t i = 0; ok && i < count; i++) {
        if (strcmp(params[i].key, "vnp_SecureHash") == 0) hash = params[i].value;
        else if (strcmp(params[i].key, "vnp_SecureHashType") != 0) params[kept++] = params[i];
    }
    bool result = false;
    if (ok && hash != NULL && strlen(hash) == 128) {
        char *data = signing_data(params, kept);
        if (data != NULL) {
            unsigned char mac[64];
            char hex[129];
            hmac_sha512((const unsigned char *)secret, strlen(secret), (const unsigned char *)data, strlen(data), mac);
            to_hex(mac, 64, hex);
            result = strcasecmp(hex, hash) == 0;
            free(data);
        }
    }
    free(params);
    free(copy);
    return result;
}
