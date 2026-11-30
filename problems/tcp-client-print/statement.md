# Client in dữ liệu server gửi ra màn hình

Viết chương trình **client** chạy bằng:

```
./print_client <địa chỉ IP> <cổng>
```

- Kết nối TCP tới server (`inet_addr`, `connect`). Không kết nối được: in lỗi ra `stderr`, thoát với mã **khác 0**.
- Nhận mọi dữ liệu server gửi và ghi ra **stdout**, giữ nguyên từng byte, **ngay khi nhận được**.
- Server đóng kết nối (`recv` trả `0`, hoặc `-1` khi bị reset): `close` socket và thoát với mã `0`.
- Client **không đọc stdin** và không gửi gì cho server.

## Ràng buộc
- Dữ liệu là byte bất kỳ: có `0x00`, có tin dở dòng (chưa có `\n`), có dòng dài hơn bộ đệm, có thể dồn vài MB một lúc.
- Tin dở dòng vẫn phải hiện ra stdout ngay, không đợi tới khi có `\n` hay tới khi server đóng.

## Bộ chấm kiểm tra
Bộ chấm dựng server giả, chạy chương trình của bạn với stdout là tệp, rồi so stdout với đúng những gì server đã gửi.

## Bẫy hay gặp
- `printf("%s", buffer)` dừng ở byte `0x00` và cần `\0` ở cuối. Hãy ghi bằng `fwrite(buffer, 1, n, stdout)` với `n` là số byte `recv` trả về.
- `stdout` có đệm: `fwrite` không đảm bảo chữ hiện ra ngay. Gọi `fflush(stdout)` sau mỗi lần ghi.
- `recv` trả `0` là server đóng; `-1` là lỗi (reset). Cả hai đều là lúc dừng vòng lặp, đừng lặp tiếp trên `-1`.

## Vì sao có bài này
Đây là nửa "nhận và in" của bài *chat-client*. Nửa "đọc bàn phím và gửi" bạn đã làm ở *tcp-client-stdin*. Bài
*chat-client* ghép cả hai bằng `select`, nên hãy chắc phần in ra stdout đúng trước.
