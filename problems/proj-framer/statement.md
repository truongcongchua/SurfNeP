# Dự án: `framer.c` — tách dòng từ luồng byte TCP

TCP là **luồng byte**, không có ranh giới thông điệp: một lần `recv` có thể trả nửa dòng, đúng một dòng, hoặc ba dòng và nửa.
Giao thức của project chia dòng bằng **LF**. `framer` là bộ đệm đứng giữa `recv` và phần xử lý: nhận byte thô, trả từng **dòng hoàn chỉnh**.

Bộ chấm đưa sẵn `framer.h`, `status.h`, `size_limits.h` **nguyên văn của project**; bạn viết `framer.c`. Không viết `main`.

```c
typedef struct {
    char buffer[RECV_BUFFER_SIZE];   // 8192 byte: byte đã nhận, chưa trả ra
    size_t buffered_length;          // số byte đang dùng trong buffer
    bool is_discarding_long_line;    // đang bỏ phần còn lại của một dòng quá dài
    bool strip_cr;                   // server: bỏ CR ngay trước LF; client: false
} framer_t;

void   framer_init(framer_t *framer, bool strip_cr);
size_t framer_free_size(const framer_t *framer);
status_t framer_feed(framer_t *framer, const char *data, size_t data_size);
framer_result_t framer_next_line(framer_t *framer, char *line, size_t line_size, size_t *line_length);
```

## Hợp đồng

**`framer_init`**: đặt về rỗng (không dở dòng, không đang bỏ dòng dài) và ghi nhớ `strip_cr`. Gọi lại là bắt đầu lại từ đầu.

**`framer_free_size`**: số byte còn trống = `RECV_BUFFER_SIZE` − số byte đang giữ. Người gọi `recv` tối đa chừng ấy byte.

**`framer_feed`**: nối `data_size` byte vào cuối bộ đệm. Nếu `data_size > framer_free_size()` thì **không nhận gì** và trả `STATUS_TRUNCATED`
(lỗi của người gọi). `data_size == 0` là hợp lệ. Thành công trả `STATUS_OK`.

**`framer_next_line`**: lấy dòng kế tiếp (`line_size >= MAX_LINE_SIZE`, tức 4096).

- `FRAMER_LINE_READY`: `line` là nội dung dòng **không có LF**, kết thúc bằng `\0`; `*line_length` là độ dài không tính `\0`
  (dòng có thể chứa byte `0`, nên `strlen` không đáng tin). Byte đã trả được loại khỏi bộ đệm (kể cả LF); phần dư dồn lên đầu.
  Gọi lại cho đến khi ra `FRAMER_NEED_MORE_DATA`. Dòng rỗng (`\n`) là một dòng hợp lệ có độ dài 0.
- `strip_cr == true`: nếu byte ngay trước LF là CR thì bỏ **đúng một** CR đó (`a\r\r\n` ra `a\r`; một CR không có LF theo sau vẫn nằm trong dòng).
  `strip_cr == false`: CR giữ nguyên.
- `FRAMER_NEED_MORE_DATA`: chưa có đủ một dòng, hãy `recv` thêm.
- **Giới hạn dòng**: một dòng tối đa **4096 byte tính cả LF** (`MAX_LINE_SIZE`), nghĩa là nội dung — **tính cả CR** — tối đa 4095 byte.
  Nội dung 4095 byte rồi LF là hợp lệ; 4096 byte rồi LF là quá dài; bộ đệm đã giữ 4096 byte mà **chưa thấy LF** thì cũng đã quá dài
  (đừng chờ thêm). Bộ đệm còn dưới 4096 byte chưa có LF thì chỉ là chưa đủ.
- `FRAMER_LINE_TOO_LONG`: báo **đúng một lần cho mỗi dòng quá dài**. `line` không dùng được. Từ lúc đó framer **bỏ mọi byte cho tới LF kế tiếp**
  (kể cả phần đến sau ở các lần `feed` khác, kể cả khi LF nằm ngay trong bộ đệm), rồi phục vụ bình thường các dòng sau.
  Dòng quá dài không bao giờ làm đầy bộ đệm quá mức: byte bị bỏ giải phóng chỗ ngay.

## Bộ chấm kiểm tra

Harness đọc kịch bản (`INIT`, `FEED`, `FEEDN`, `DRAIN`, `BYTES`, `CHUNKS`), gọi hàm của bạn và in mỗi dòng/sự kiện (độ dài, mã băm, vài byte đầu)
cùng `free=` sau mỗi bước. Các ca thử gồm dòng chia từng byte, nhiều dòng một lần feed, dòng đúng 4095/4096 byte, CR chiếm một chỗ trong giới hạn,
dòng quá dài đến từng mảnh, hai dòng quá dài liền nhau, `feed` vượt chỗ trống, bộ đệm đầy 8192 byte không có LF, và luồng ngẫu nhiên chia mảnh tùy ý
(kết quả **không được phụ thuộc cách chia mảnh**). Vùng sau `line` có canary: ghi lấn bị phát hiện.

## Ví dụ

Server (`strip_cr = 1`) nhận `PING|1\r\nLOG` thì trả dòng `PING|1` rồi `NEED_MORE_DATA` (còn `LOG` trong bộ đệm); nhận tiếp `IN\n` thì trả dòng `LOGIN`.

## Kiến thức nền

Đây là kỹ thuật *line framing* của mọi giao thức văn bản (SMTP, HTTP, Redis, FTP). Vòng đọc của server: `recv` tối đa `framer_free_size` byte → `framer_feed`
→ lặp `framer_next_line` → với mỗi dòng gọi `codec_split` (bài `proj-codec`) rồi `dispatch`. Giới hạn dòng + "bỏ tới LF" là thứ chặn một client gửi
vài megabyte không xuống dòng để làm cạn bộ nhớ hoặc làm lệch ranh giới mọi lệnh sau.
