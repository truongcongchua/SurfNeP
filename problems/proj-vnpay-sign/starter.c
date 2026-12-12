#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <time.h>

#include "vnpay.h"

// Không viết main(): bộ chấm có main riêng. hmac_sha512(...) có sẵn (khai báo trong vnpay.h).

int vnpay_urlencode(const char *in, char *out, size_t out_size) {
    // TODO: chữ-số -_. giữ nguyên, khoảng trắng -> '+', byte khác -> %XX (hex hoa); không vừa -> VNPAY_TRUNCATED
    (void)in; (void)out; (void)out_size;
    return VNPAY_TRUNCATED;
}

int vnpay_build_url(const vnpay_config_t *cfg, long order_id, long amount, const char *order_info, const char *client_ip, long created_at,
                    char *out, size_t out_size) {
    // TODO: 13 tham số vnp_*, sắp xếp theo tên, bỏ giá trị rỗng, urlencode giá trị, HMAC-SHA512(secret, data) hex thường, thêm &vnp_SecureHash=
    (void)cfg; (void)order_id; (void)amount; (void)order_info; (void)client_ip; (void)created_at; (void)out; (void)out_size;
    return VNPAY_INVALID_VALUE;
}

bool vnpay_verify(const char *secret, const char *query) {
    // TODO: tách &, giải mã giá trị, bỏ vnp_SecureHash/vnp_SecureHashType, ký lại phần còn lại rồi so (không phân biệt hoa thường)
    (void)secret; (void)query;
    return false;
}
