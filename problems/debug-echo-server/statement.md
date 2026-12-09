# Debug 1a: Echo server bị lỗi

Đây là bài **luyện debug**. Bạn nhận một server echo đã viết sẵn, **biên dịch được và chạy được**, nhưng cho kết quả sai.
Nhiệm vụ: tự tìm và sửa lỗi cho tới khi bộ chấm báo AC.

Bài cặp: **Debug 1b: Echo client bị lỗi** (viết client cho đúng giao thức này). Cặp chỉ xong khi cả hai bài đều AC.

## Yêu cầu đúng của server

Chạy bằng `./server <cổng>`. Server gửi trả **nguyên vẹn từng byte** nhận được từ client (kể cả byte `0x00` và dữ liệu
nhị phân), cho đến khi client đóng kết nối.

- Phục vụ **lần lượt** từng client là đủ (server lặp). Xong client này thì `accept` client tiếp theo.
- Server **không được thoát** khi một client ngắt kết nối.
- Cổng lấy từ **tham số dòng lệnh** `argv[1]`.

## Ví dụ

```
client gửi: "xin chao\n"    →  server gửi lại: "xin chao\n"
client gửi 3 byte 00 FF 41  →  server gửi lại: 00 FF 41
```

## Báo cáo lỗi từ người dùng

> "Tôi chạy `./server 9000` rồi `nc 127.0.0.1 9000` thì không kết nối được, hết thời gian chờ."
> "Sau khi sửa được, client đầu tiên dùng bình thường. Ngắt nó đi thì client thứ hai gõ gì cũng không thấy trả lời."
> "Gửi file nhị phân thì nhận về bị cụt, hình như dừng ở chỗ nào đó."
> "Chạy một lúc lâu với rất nhiều client thì server bắt đầu không nhận thêm kết nối nữa."

**Code khung có 4 lỗi.** Một lỗi lộ ngay khi chạy, hai lỗi chỉ lộ khi dùng đúng cách (ngắt client, gửi nhị phân),
một lỗi chỉ lộ sau khi nhiều client đã đi qua. Chúng xuất hiện **lần lượt**: sửa xong lỗi này mới thấy lỗi kế.

## Cách làm

1. Bấm **Tải bộ debug** ở đầu đề, giải nén, mở thư mục bằng VS Code (WSL).
2. Biên dịch và chạy theo `CHAY.txt`. Dùng `client.c` đi kèm hoặc `nc` để thử.
3. Tìm lỗi bằng gdb, `printf`, hoặc bật ASan; sửa từng lỗi một.
4. Dán code đã sửa vào khung Code (hoặc dùng nút **Mở file .c từ máy**), rồi bấm **Nộp bài**.

Sau khi AC, tab **Lỗi đã cài** hiện đủ 4 lỗi, cách tìm ra và cách sửa.

## Ràng buộc và bộ chấm kiểm tra
- Dữ liệu là **luồng byte** bất kỳ (kể cả `0x00`), đến thành mảnh ngẫu nhiên hoặc dính thành khối lớn (tới 1 MB).
- Client có thể ngừng gửi (`shutdown`) rồi chờ đọc: server phải gửi trả **hết** rồi mới đóng.
- Chương trình chạy với giới hạn **256 file descriptor**; bộ chấm cho 300 client lần lượt vào-ra.
