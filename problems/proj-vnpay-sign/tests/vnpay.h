// vnpay.h — giao diện của module ký/kiểm tra URL VNPAY (project: commit #20). Bạn viết vnpay.c; hmac_sha512 do bộ chấm cung cấp.
#ifndef VNPAY_H
#define VNPAY_H

#include <stdbool.h>
#include <stddef.h>

#define VNPAY_OK 0
#define VNPAY_INVALID_VALUE 200   // order_id/amount ngoài phạm vi
#define VNPAY_TRUNCATED 1002      // không vừa bộ đệm

typedef struct {
    const char *tmn_code;     // vnp_TmnCode
    const char *secret;       // khóa HMAC (vnp_HashSecret)
    const char *pay_url;      // ví dụ https://sandbox.vnpayment.vn/paymentv2/vpcpay.html
    const char *return_url;   // vnp_ReturnUrl
    int hold_seconds;         // thời gian giữ ghế: vnp_ExpireDate = vnp_CreateDate + hold_seconds
} vnpay_config_t;

// Có sẵn (bộ chấm cung cấp, không viết lại): HMAC-SHA512 theo RFC 2104, `out` đủ 64 byte.
void hmac_sha512(const unsigned char *key, size_t key_len, const unsigned char *msg, size_t msg_len, unsigned char out[64]);

// BẠN VIẾT:
int vnpay_urlencode(const char *in, char *out, size_t out_size);
int vnpay_build_url(const vnpay_config_t *cfg, long order_id, long amount, const char *order_info, const char *client_ip, long created_at,
                    char *out, size_t out_size);
bool vnpay_verify(const char *secret, const char *query);

#endif
