# Dự án: ký và kiểm tra URL thanh toán VNPAY

Khi người dùng bấm "Thanh toán", server tạo **một URL** của cổng VNPAY chứa mã đơn, số tiền, hạn thanh toán... và một **chữ ký HMAC-SHA512** bằng khóa bí mật chung.
Ngược lại, khi VNPAY gọi vào server (IPN, Return URL), server phải **kiểm tra chữ ký** của chuỗi query nhận được trước khi tin bất cứ điều gì trong đó (commit #20 của project).
Bài này là phần "mật mã nhỏ" đó. Bộ chấm đưa sẵn `vnpay.h` và hàm `hmac_sha512` (môi trường chấm không có OpenSSL; project thật gọi `HMAC(EVP_sha512(), ...)`); bạn viết `vnpay_urlencode`, `vnpay_build_url`, `vnpay_verify`. Không viết `main`.

```c
void hmac_sha512(const unsigned char *key, size_t key_len, const unsigned char *msg, size_t msg_len, unsigned char out[64]);   // có sẵn
int  vnpay_urlencode(const char *in, char *out, size_t out_size);
int  vnpay_build_url(const vnpay_config_t *cfg, long order_id, long amount, const char *order_info, const char *client_ip, long created_at,
                     char *out, size_t out_size);
bool vnpay_verify(const char *secret, const char *query);
```

## `vnpay_urlencode`

Mã hóa **đúng như `urlencode` của PHP** (VNPAY dùng kiểu này): chữ và số ASCII, `-`, `_`, `.` giữ nguyên; **khoảng trắng thành `+`**; mọi byte khác (kể cả `~`, `*`, `'`, `(`, `)`, `!`, và từng byte của UTF-8) thành `%XX` **hex in hoa**.
Kết quả cả `\0` không vừa `out_size` (kể cả `out_size == 0`) thì trả `VNPAY_TRUNCATED`; ngược lại `VNPAY_OK`. Không ghi quá `out_size` byte.

## `vnpay_build_url`

Dựng URL thanh toán cho một đơn. Các tham số **cố định** và tham số theo đơn, **sắp xếp theo tên (so sánh từng byte, tăng dần)** rồi nối `tên=urlencode(giá trị)` bằng `&`; **tham số có giá trị rỗng bị bỏ**:

| Tham số | Giá trị |
|---|---|
| `vnp_Amount` | `amount × 100` (VNPAY quy định nhân 100) |
| `vnp_Command` | `pay` |
| `vnp_CreateDate` | giờ tạo `created_at` theo **giờ Việt Nam (UTC+7)**, dạng `yyyyMMddHHmmss` |
| `vnp_CurrCode` | `VND` |
| `vnp_ExpireDate` | như `vnp_CreateDate` nhưng của `created_at + cfg->hold_seconds` |
| `vnp_IpAddr` | `client_ip` |
| `vnp_Locale` | `vn` |
| `vnp_OrderInfo` | `order_info` (rỗng thì bỏ cả tham số) |
| `vnp_OrderType` | `other` |
| `vnp_ReturnUrl` | `cfg->return_url` |
| `vnp_TmnCode` | `cfg->tmn_code` |
| `vnp_TxnRef` | `<order_id>-<created_at>` |
| `vnp_Version` | `2.1.0` |

Gọi chuỗi vừa ghép (chưa có chữ ký) là `data`. Chữ ký = `HMAC-SHA512(cfg->secret, data)` viết thành **128 ký tự hex chữ thường**. URL kết quả:

```
<cfg->pay_url>?<data>&vnp_SecureHash=<chữ ký>
```

(`pay_url` giữ nguyên, không mã hóa.) `order_id < 1`, `amount < 1` hoặc `amount > 9999999999` thì trả `VNPAY_INVALID_VALUE` (200). URL (cả `\0`) không vừa `out_size` thì `VNPAY_TRUNCATED`. Ngược lại `VNPAY_OK`.

## `vnpay_verify`

`query` là chuỗi query nhận được (không có dấu `?`), dạng `tên=giá trị&tên=giá trị...`. Trả `true` **khi và chỉ khi** chữ ký đúng:

1. Tách theo `&`; mỗi phần phải có `=` (tên là phần trước dấu `=` đầu tiên). **Giải mã giá trị**: `+` thành khoảng trắng, `%XX` (hex hoa hoặc thường) thành byte.
2. Từ chối (`false`) nếu: query rỗng, có phần không có `=` (kể cả phần rỗng do `&&` hay `&` ở đầu/cuối), `%` hỏng hay `%00` trong giá trị, **hai tham số trùng tên**, không có `vnp_SecureHash`, hoặc `vnp_SecureHash` không đúng 128 ký tự.
3. Bỏ `vnp_SecureHash` và `vnp_SecureHashType` khỏi tập tham số. Tập còn lại — **mọi tham số, kể cả tham số lạ không có trong URL bạn tạo** — được sắp xếp theo tên, bỏ giá trị rỗng, **mã hóa lại bằng `vnpay_urlencode`** rồi ghép như `data` ở trên.
4. Tính HMAC-SHA512 bằng `secret` và so với `vnp_SecureHash` **không phân biệt hoa thường** (VNPAY có thể gửi chữ hoa).

Vì mã hóa lại sau khi giải mã nên thứ tự các tham số trong query nhận được không quan trọng, và `%20` hay `+` cho cùng một khoảng trắng đều được. (Bản thật nên so sánh chữ ký bằng hàm thời gian hằng để chống tấn công đo thời gian; bộ chấm không kiểm tra điều này.)

## Bộ chấm kiểm tra

Harness gọi hàm theo kịch bản `ENC`, `BUILD`, `VERIFY` và đối chiếu với `hmac`/`hashlib` của Python: mọi byte đầu vào của `urlencode`, bộ đệm vừa khít hoặc thiếu 1 byte, ký tự đặc biệt và tiếng Việt trong thông tin đơn,
giờ quanh nửa đêm giờ Việt Nam và năm 2000/2100, `hold_seconds` qua nửa đêm, các giá trị biên của `order_id`/`amount`, `vnp_SecureHash` in hoa/thiếu/sai độ dài, `vnp_SecureHashType`, thứ tự tham số đảo lộn, `+` và `%20`,
tham số rỗng, `%` hỏng, khóa trùng, khóa bí mật sai; cuối cùng 40 vòng ngẫu nhiên "tạo rồi kiểm tra" (cả khi đã sửa một ký tự).

## Ví dụ

`vnpay_build_url` với `tmn = ABC12345`, đơn 55, 2.500.000 đ, tạo lúc `1797300100` (2026-12-15 09:01:40 giờ Việt Nam), `hold_seconds = 900`, `order_info = "Thanh toan don 55"` cho
`...?vnp_Amount=250000000&vnp_Command=pay&vnp_CreateDate=20261215090140&vnp_CurrCode=VND&vnp_ExpireDate=20261215091640&vnp_IpAddr=127.0.0.1&vnp_Locale=vn&vnp_OrderInfo=Thanh+toan+don+55&...&vnp_TxnRef=55-1797300100&vnp_Version=2.1.0&vnp_SecureHash=<128 hex>`.

## Kiến thức nền

Chữ ký chỉ bảo vệ được khi **hai bên ghép dữ liệu giống hệt nhau từng byte**: cùng thứ tự, cùng kiểu mã hóa (`+` hay `%20`, hoa hay thường), cùng quy tắc với tham số rỗng. Mọi lệch nhỏ đều làm chữ ký đúng bị từ chối — và ngược lại,
một cách ghép mơ hồ (bỏ qua tham số lạ, khóa trùng) có thể để lọt dữ liệu giả. Vì vậy `vnpay_verify` ký lại **toàn bộ** tập tham số nhận được chứ không chỉ các tham số mình biết.
