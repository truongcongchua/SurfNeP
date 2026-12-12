# Dự án: xử lý IPN của VNPAY — chữ ký, đối chiếu đơn, số tiền, lặp, đến muộn

**IPN** (Instant Payment Notification) là lời gọi HTTP của VNPAY vào server để báo kết quả thanh toán; **chỉ IPN (và `querydr`) mới được phép cấp vé** (business-rules mục 3.4).
Mọi thứ trong IPN có thể bị kẻ xấu giả, nên server phải kiểm tra theo **đúng thứ tự** VNPAY quy định rồi trả JSON `RspCode` để VNPAY biết có phải gửi lại hay không. Đây là lõi của commit #21.

Bài này là một **server HTTP độc lập**: `./server <cổng HTTP> <khóa bí mật>`. Server đọc các đơn mẫu từ `orders.txt` trong thư mục chạy (không có cổng giao thức dòng, không có đăng nhập). Dùng lại phần HTTP của `proj-http-listener`
(mỗi kết nối một luồng, đọc tới `\r\n\r\n`, `404`/`405`, `Content-Length`) và phần ký của `proj-vnpay-sign` (`vnpay_urlencode`, `vnpay_verify`); HMAC-SHA512 xem phụ lục.

## Đơn mẫu: `orders.txt`

Mỗi dòng (`#` là chú thích): `<id> <giờ tạo unix> <số tiền VND> <số khách> <trạng thái>`; trạng thái đầu có thể là `PENDING_PAYMENT`, `VERIFYING`, `PAID`, `FAILED`, `EXPIRED`. Mã giao dịch của đơn là `vnp_TxnRef = <id>-<giờ tạo>`.

## `GET /vnpay/ipn?<query>`

Luôn trả HTTP `200`, `Content-Type: application/json`, thân đúng hai khóa `{"RspCode":"<mã>","Message":"<mô tả>"}`. Kiểm tra **tuần tự**, gặp lỗi đầu tiên thì trả mã đó:

| Bước | `RspCode` | Điều kiện sai |
|---|---|---|
| 1 | `97` | chữ ký sai/thiếu (đúng quy tắc `vnpay_verify`: ký lại **mọi** tham số nhận được; chữ ký không phân biệt hoa thường; bỏ `vnp_SecureHashType`) |
| 2 | `01` | không tìm thấy đơn: `vnp_TxnRef` thiếu hoặc không có dạng `<số>-<số>`, mã đơn không có, hoặc **giờ tạo không khớp** đơn đó |
| 3 | `04` | `vnp_Amount` (thiếu, không phải số, hoặc khác) **không đúng bằng `số tiền × 100`** của đơn |
| 4 | `02` | đơn đã `PAID` |
| 5 | `00` | xử lý được (xem dưới) |

Bước 5 — kết quả thanh toán là **thành công** khi `vnp_ResponseCode == "00"` **và** `vnp_TransactionStatus == "00"` (thiếu tham số nào thì coi là không thành công):

- Đơn đang chờ (`PENDING_PAYMENT` hoặc `VERIFYING`): thành công → `PAID` và **cấp vé** (số vé = số khách); không thành công → `FAILED`, không cấp vé. Cả hai trả `00` (VNPAY chỉ cần biết ta đã nhận).
- Đơn đã `EXPIRED` hoặc `FAILED` (tiền đã bị trừ mà ta không còn giữ ghế — business-rules mục 3.4, quy tắc 5): **IPN thành công đến lần đầu** → ghi nhận tiền, tạo **yêu cầu hoàn 100%** (`refund = số tiền đơn`), **không cấp vé**, **không đổi trạng thái đơn**, trả `00`.
  IPN thành công đến lần hai, hoặc IPN không thành công → `02` (đã ghi nhận / không còn gì để làm).

**Idempotent**: IPN lặp 10 lần chỉ cấp vé một lần; 20 IPN giống hệt đến cùng lúc thì đúng một cái nhận `00`, còn lại `02` — kiểm tra và đổi trạng thái trong cùng một lần khóa.

## `GET /status?ref=<id>` (chỉ để bộ chấm quan sát)

`200` với `{"order":<id>,"status":"<trạng thái>","tickets":<số vé đã cấp>,"refund":<số tiền cần hoàn>}`; không có đơn → `404`.

## Log

Mỗi yêu cầu một dòng vào `server.log`: `<giờ ISO> HTTP <ip:cổng> <phương thức> <đường dẫn> <mã>` — **không ghi query string** (chứa chữ ký, số tiền, mã giao dịch).

## Bộ chấm kiểm tra

Đủ năm bước và thứ tự kiểm tra (chữ ký đi trước mọi thứ, số tiền đi trước "đã xác nhận"); chữ ký hoa/thường, `vnp_SecureHashType`, tham số lạ nằm trong chữ ký, thứ tự đảo, `%20` và `+`; mọi kiểu `vnp_TxnRef` sai; mọi kiểu `vnp_Amount` sai;
mã phản hồi thất bại; IPN muộn cho đơn `EXPIRED`/`FAILED`; IPN lặp 10 lần; 20 IPN đồng thời một đơn; 30 đơn song song; log không có query.

## Phụ lục: SHA-512 và HMAC-SHA512

Môi trường chấm không có OpenSSL (project thật dùng `HMAC(EVP_sha512(), ...)`). Có thể chép nguyên đoạn dưới vào bài nộp (cần `#include <stdlib.h>` cho `malloc`):

```c
// SHA-512 và HMAC-SHA512 (RFC 6234, RFC 2104). Tự viết vì môi trường chấm không có OpenSSL; project thật gọi HMAC(EVP_sha512(), ...).
#include <stdint.h>
#include <string.h>

static const uint64_t SHA512_K[80] = {
    0x428a2f98d728ae22ULL, 0x7137449123ef65cdULL,
    0xb5c0fbcfec4d3b2fULL, 0xe9b5dba58189dbbcULL,
    0x3956c25bf348b538ULL, 0x59f111f1b605d019ULL,
    0x923f82a4af194f9bULL, 0xab1c5ed5da6d8118ULL,
    0xd807aa98a3030242ULL, 0x12835b0145706fbeULL,
    0x243185be4ee4b28cULL, 0x550c7dc3d5ffb4e2ULL,
    0x72be5d74f27b896fULL, 0x80deb1fe3b1696b1ULL,
    0x9bdc06a725c71235ULL, 0xc19bf174cf692694ULL,
    0xe49b69c19ef14ad2ULL, 0xefbe4786384f25e3ULL,
    0x0fc19dc68b8cd5b5ULL, 0x240ca1cc77ac9c65ULL,
    0x2de92c6f592b0275ULL, 0x4a7484aa6ea6e483ULL,
    0x5cb0a9dcbd41fbd4ULL, 0x76f988da831153b5ULL,
    0x983e5152ee66dfabULL, 0xa831c66d2db43210ULL,
    0xb00327c898fb213fULL, 0xbf597fc7beef0ee4ULL,
    0xc6e00bf33da88fc2ULL, 0xd5a79147930aa725ULL,
    0x06ca6351e003826fULL, 0x142929670a0e6e70ULL,
    0x27b70a8546d22ffcULL, 0x2e1b21385c26c926ULL,
    0x4d2c6dfc5ac42aedULL, 0x53380d139d95b3dfULL,
    0x650a73548baf63deULL, 0x766a0abb3c77b2a8ULL,
    0x81c2c92e47edaee6ULL, 0x92722c851482353bULL,
    0xa2bfe8a14cf10364ULL, 0xa81a664bbc423001ULL,
    0xc24b8b70d0f89791ULL, 0xc76c51a30654be30ULL,
    0xd192e819d6ef5218ULL, 0xd69906245565a910ULL,
    0xf40e35855771202aULL, 0x106aa07032bbd1b8ULL,
    0x19a4c116b8d2d0c8ULL, 0x1e376c085141ab53ULL,
    0x2748774cdf8eeb99ULL, 0x34b0bcb5e19b48a8ULL,
    0x391c0cb3c5c95a63ULL, 0x4ed8aa4ae3418acbULL,
    0x5b9cca4f7763e373ULL, 0x682e6ff3d6b2b8a3ULL,
    0x748f82ee5defb2fcULL, 0x78a5636f43172f60ULL,
    0x84c87814a1f0ab72ULL, 0x8cc702081a6439ecULL,
    0x90befffa23631e28ULL, 0xa4506cebde82bde9ULL,
    0xbef9a3f7b2c67915ULL, 0xc67178f2e372532bULL,
    0xca273eceea26619cULL, 0xd186b8c721c0c207ULL,
    0xeada7dd6cde0eb1eULL, 0xf57d4f7fee6ed178ULL,
    0x06f067aa72176fbaULL, 0x0a637dc5a2c898a6ULL,
    0x113f9804bef90daeULL, 0x1b710b35131c471bULL,
    0x28db77f523047d84ULL, 0x32caab7b40c72493ULL,
    0x3c9ebe0a15c9bebcULL, 0x431d67c49c100d4cULL,
    0x4cc5d4becb3e42b6ULL, 0x597f299cfc657e2aULL,
    0x5fcb6fab3ad6faecULL, 0x6c44198c4a475817ULL
};

static const uint64_t SHA512_H0[8] = {
    0x6a09e667f3bcc908ULL, 0xbb67ae8584caa73bULL,
    0x3c6ef372fe94f82bULL, 0xa54ff53a5f1d36f1ULL,
    0x510e527fade682d1ULL, 0x9b05688c2b3e6c1fULL,
    0x1f83d9abfb41bd6bULL, 0x5be0cd19137e2179ULL
};

#define ROR64(x, n) (((x) >> (n)) | ((x) << (64 - (n))))

static void sha512_block(uint64_t state[8], const unsigned char *block) {
    uint64_t w[80];
    for (int i = 0; i < 16; i++) {
        w[i] = 0;
        for (int j = 0; j < 8; j++) w[i] = (w[i] << 8) | block[i * 8 + j];
    }
    for (int i = 16; i < 80; i++) {
        uint64_t s0 = ROR64(w[i - 15], 1) ^ ROR64(w[i - 15], 8) ^ (w[i - 15] >> 7);
        uint64_t s1 = ROR64(w[i - 2], 19) ^ ROR64(w[i - 2], 61) ^ (w[i - 2] >> 6);
        w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    uint64_t a = state[0], b = state[1], c = state[2], d = state[3], e = state[4], f = state[5], g = state[6], h = state[7];
    for (int i = 0; i < 80; i++) {
        uint64_t s1 = ROR64(e, 14) ^ ROR64(e, 18) ^ ROR64(e, 41);
        uint64_t ch = (e & f) ^ (~e & g);
        uint64_t t1 = h + s1 + ch + SHA512_K[i] + w[i];
        uint64_t s0 = ROR64(a, 28) ^ ROR64(a, 34) ^ ROR64(a, 39);
        uint64_t maj = (a & b) ^ (a & c) ^ (b & c);
        uint64_t t2 = s0 + maj;
        h = g; g = f; f = e; e = d + t1; d = c; c = b; b = a; a = t1 + t2;
    }
    state[0] += a; state[1] += b; state[2] += c; state[3] += d; state[4] += e; state[5] += f; state[6] += g; state[7] += h;
}

static void sha512(const unsigned char *msg, size_t len, unsigned char out[64]) {
    uint64_t state[8];
    memcpy(state, SHA512_H0, sizeof(state));
    size_t full = len / 128;
    for (size_t i = 0; i < full; i++) sha512_block(state, msg + i * 128);
    unsigned char tail[256];
    size_t rest = len - full * 128;
    memset(tail, 0, sizeof(tail));
    memcpy(tail, msg + full * 128, rest);
    tail[rest] = 0x80;
    size_t tail_len = rest < 112 ? 128 : 256;
    uint64_t bits = (uint64_t)len * 8;
    for (int i = 0; i < 8; i++) tail[tail_len - 1 - i] = (unsigned char)(bits >> (8 * i));
    for (size_t off = 0; off < tail_len; off += 128) sha512_block(state, tail + off);
    for (int i = 0; i < 8; i++)
        for (int j = 0; j < 8; j++) out[i * 8 + j] = (unsigned char)(state[i] >> (56 - 8 * j));
}

static void hmac_sha512(const unsigned char *key, size_t key_len, const unsigned char *msg, size_t msg_len, unsigned char out[64]) {
    unsigned char k[128], inner_pad[128], outer_pad[128], inner[64];
    memset(k, 0, sizeof(k));
    if (key_len > 128) sha512(key, key_len, k);
    else memcpy(k, key, key_len);
    for (int i = 0; i < 128; i++) {
        inner_pad[i] = k[i] ^ 0x36;
        outer_pad[i] = k[i] ^ 0x5c;
    }
    size_t total = 128 + msg_len;
    unsigned char *buffer = malloc(total > 192 ? total : 192);
    memcpy(buffer, inner_pad, 128);
    memcpy(buffer + 128, msg, msg_len);
    sha512(buffer, total, inner);
    memcpy(buffer, outer_pad, 128);
    memcpy(buffer + 128, inner, 64);
    sha512(buffer, 192, out);
    free(buffer);
}
```
