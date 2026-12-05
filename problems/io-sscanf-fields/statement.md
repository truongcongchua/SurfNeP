# Tách trường lệnh bằng sscanf nâng cao

Bài trước chỉ dùng `%d`, `%s`, `%lf`. Server thật cần nhiều hơn: trường có dấu cách, trường ngăn bởi ký tự khác,
số 64 bit, và "phần còn lại của dòng".

| Mẫu | Nghĩa |
|---|---|
| `%15[^\|]` | đọc **tối đa 15 ký tự khác `\|`** (kể cả dấu cách). **Không** bỏ qua khoảng trắng đầu. Khớp 0 ký tự thì thất bại |
| `%31[^ ]` | như trên nhưng dừng ở dấu cách |
| `%lld` | số nguyên 64 bit (`long long`) |
| `%n` | ghi số ký tự đã đọc tới đó vào một `int`; **không** tính vào giá trị trả về |
| dấu cách trong mẫu | khớp **không hoặc nhiều** khoảng trắng |

`%s` và `%d` bỏ qua khoảng trắng đầu, `%[...]` thì không. Cách hay dùng: kiểm tra tiền tố bằng `strncmp`, rồi gọi `sscanf`
trên `line + độ_dài_tiền_tố`.

## Đề bài

Mỗi dòng `stdin` là một lệnh. Bỏ `\r\n` ở cuối rồi in **đúng một** dòng kết quả cho mỗi dòng đầu vào
(dòng rỗng cũng vậy). Lệnh phân biệt hoa thường, bắt đầu ngay đầu dòng.

**`SEARCH <đi>|<đến>|<ngày>`**: sau chữ `SEARCH` là đúng **một** dấu cách, rồi đúng 3 trường ngăn bởi 2 dấu `|`.
Mỗi trường dài 1 đến 15 ký tự bất kỳ (trừ `|`), được chứa dấu cách (kể cả đầu/cuối trường). In
`SEARCH [<đi>] [<đến>] [<ngày>]`.

**`LOGIN user=<u> pass=<p>`**: sau `user=` là ngay `u` gồm 1 đến 31 ký tự khác dấu cách, rồi một hay nhiều dấu cách,
rồi `pass=`, rồi `p` là **toàn bộ phần còn lại của dòng** (1 đến 63 ký tự, có thể chứa dấu cách). In
`LOGIN [<u>] [<p>]`.

**`PRICE <số lượng> <đơn giá>`**: sau `PRICE` là một hay nhiều dấu cách, hai số nguyên không dấu từ `0` đến `1000000000`,
cách nhau bởi dấu cách; cuối dòng có thể còn dấu cách thừa. In `PRICE total=<số lượng × đơn giá>`.

Mọi dòng khác, kể cả lệnh đúng tên nhưng sai cú pháp, in `ERR`.

## Ví dụ

Đầu vào:
```
SEARCH HAN|SGN|2026-12-20
SEARCH Ha Noi|Sai Gon |20 Dec
LOGIN user=an pass=mat khau 1
PRICE 1000000000 1000000000
PRICE 5
SEARCH A||C
```
Đầu ra:
```
SEARCH [HAN] [SGN] [2026-12-20]
SEARCH [Ha Noi] [Sai Gon ] [20 Dec]
LOGIN [an] [mat khau 1]
PRICE total=1000000000000000000
ERR
ERR
```

## Ràng buộc và bộ chấm kiểm tra
- Mỗi dòng dài tối đa 200 ký tự; dòng cuối có thể không có `\n`; có thể có `\r\n`.
- Số nguyên trong `PRICE` có tối đa 18 chữ số và có thể có số 0 đứng đầu; số âm hoặc lớn hơn `1000000000` là `ERR`.
- Tích tối đa `10^18` cần `long long`; tính bằng `int` sẽ sai.
- `LOGIN user= x pass=y` (thiếu `u`) là `ERR`; `PRICE5 6` và `SEARCHA|B|C` là `ERR`.

## Kiến thức nền
`sscanf` dừng ở thất bại đầu tiên nhưng **vẫn trả về số trường đã gán**, nên phần còn lại của mẫu có thể đã bị bỏ qua mà
bạn không biết. Với `%n`, đặt `n = 0` trước khi gọi và kiểm tra `n > 0` để biết **chữ `pass=` cuối mẫu có khớp thật không**.
