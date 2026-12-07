---
title: "Hàm đọc/ghi trong C: tham số, giá trị trả về, cách báo hết dữ liệu"
chapter: 1
ref: "Lab07 (stdio), lab08 (open/read/write); bộ bài io-* trong study plan \"Luyện hàm đọc ghi trong C\""
---

## Quy tắc nhớ nhanh
| Họ hàm | Đối tượng | Báo lỗi | Báo hết dữ liệu |
|---|---|---|---|
| `f*` (stdio, có bộ đệm) | `FILE *` | `NULL` hoặc `EOF` | `EOF` (`fgetc`), `NULL` (`fgets`), trả ít hơn yêu cầu (`fread`) |
| `read/write/recv/send` (POSIX) | `int fd` | `-1` | `read`/`recv` trả **`0`** |

Cách học: mỗi hàm nhớ ba thứ: **tham số, giá trị trả về, và bẫy**.

## Đọc/ghi theo dòng và ký tự
| Hàm | Giá trị trả về | Bẫy |
|---|---|---|
| `char *fgets(buf, size, fp)` | `buf`; `NULL` khi hết/lỗi | đọc tối đa `size-1` byte, **giữ `'\n'`**; bỏ bằng `buf[strcspn(buf, "\n")] = 0` |
| `int fputs(s, fp)` | `EOF` khi lỗi | **không** tự thêm `'\n'` (khác `puts`) |
| `int fgetc(fp)` | byte `0..255` hoặc `EOF` | phải lưu vào **`int`**, không phải `char` |
| `int fputc(c, fp)` | `c`, hoặc `EOF` khi lỗi | |

## Định dạng
| Hàm | Giá trị trả về | Bẫy |
|---|---|---|
| `int sscanf(str, fmt, ...)` / `fscanf(fp, ...)` | **số trường đã gán**; `EOF` nếu hết dữ liệu trước trường đầu | `%s` phải có độ rộng (`%19s`); `%[^|]` không bỏ qua khoảng trắng; `%n` không tính vào kết quả; thêm trường thử `%1s` để biết còn dư |
| `int snprintf(buf, size, fmt, ...)` | độ dài **đáng lẽ** ghi (không tính `'\0'`) | trả `>= size` nghĩa là bị cắt; `cap - len` âm thì tràn bộ đệm |
| `int fprintf(fp, fmt, ...)` | số ký tự đã ghi (âm nếu lỗi) | không bao giờ truyền chuỗi người dùng làm `fmt`; ghi vào bộ đệm `FILE`, chỉ chắc chắn vào tệp sau `fclose`/`fflush` |
| `double strtod(s, &end)` | giá trị đọc được; `end` trỏ ký tự đầu không dùng | chỉ 2 tham số (không `base`); nhận cả `0x1F`, `inf`, `nan`, khoảng trắng đầu; `ERANGE` cả khi tràn trên lẫn tràn dưới; `atof` không báo lỗi |
| `int sprintf(buf, fmt, ...)` | số ký tự ghi vào `buf` (không tính `'\0'`, có tính `'\n'`) | đích là `char *` không phải `FILE *`; không giới hạn kích thước (dùng `snprintf`); dùng giá trị trả về làm độ dài cho `fwrite`/`write`/`send`, không dùng `sizeof buf` |

## Chuỗi
| Hàm | Ghi nhớ |
|---|---|
| `strcmp(a, b)` | `0` khi **bằng nhau** (nên `if (strcmp(a, b))` là "khác") |
| `strncmp(a, b, n)` | so tiền tố; `strncmp(s, "GET", 3)` cũng khớp `GETX`, hãy so cả dấu cách |
| `strchr` / `strrchr` / `strstr` | trả con trỏ hoặc `NULL`; vị trí là `p - s` chỉ khi `p != NULL` |
| `strtok(s, delim)` | lần đầu `s`, lần sau `NULL`; `delim` là **tập ký tự**; gộp phân cách liền nhau; **sửa chuỗi gốc**; không lồng nhau được (dùng `strtok_r`) |
| `strtol(s, &end, 10)` | thất bại khi `end == s` hoặc `*end != '\0'`; bỏ qua khoảng trắng đầu; không báo tràn `int` |
| `memcpy` / `memmove` / `memchr` | chồng lấn thì `memmove`; dữ liệu mạng có `0x00` nên dùng `mem*` và độ dài tường minh |

## Mở, đóng, định vị
| Hàm | Ghi nhớ |
|---|---|
| `fopen(path, mode)` | `"r"` đọc; `"w"` ghi, **xoá** nội dung cũ; `"a"` ghi nối (bỏ qua `fseek`); `"r+b"` đọc/ghi không xoá; lỗi trả `NULL` |
| `fclose(fp)` | mỗi `fopen` thành công cần đúng một `fclose`, ở **mọi** đường thoát; quên thì mất dữ liệu chưa đẩy và rò fd |
| `fseek(fp, off, whence)` | `SEEK_SET/CUR/END`; `0` là thành công; giữa đọc và ghi phải `fseek`/`fflush` |
| `long ftell(fp)` | vị trí hiện tại; kích thước tệp: `fseek(fp, 0, SEEK_END); ftell(fp)` |
| `feof(fp)` | đúng **sau** một lần đọc thất bại; **không** dùng làm điều kiện vòng lặp |

## Đọc/ghi nhị phân
| Hàm | Giá trị trả về |
|---|---|
| `fread(ptr, size, nmemb, fp)` | số **phần tử** đọc được, không phải số byte. `fread(buf, 1, n, fp)` trả đúng số byte. Nhỏ hơn `nmemb` là hết tệp hoặc lỗi |
| `fwrite(ptr, size, nmemb, fp)` | số **phần tử** đã ghi; kiểm tra bằng `nmemb` |

Mảng struct: `fwrite(a, sizeof(Rec), n, fp)` và `fread(a, sizeof(Rec), max, fp)`: `size` là phần tử, `nmemb` là số lượng.

## Cấp thấp POSIX (nền của socket)
| Hàm | Giá trị trả về |
|---|---|
| `open(path, flags, mode)` | fd `>= 0` hoặc `-1`; `O_CREAT` **bắt buộc** có `mode` (vd. `0644`); `O_TRUNC` cắt về 0, `O_APPEND` ghi cuối, `O_EXCL` lỗi nếu đã có |
| `read(fd, buf, n)` | số byte `> 0`; **`0` = hết**; `-1` = lỗi. Không tự thêm `'\0'`. **Có thể ít hơn `n`** |
| `write(fd, buf, n)` | số byte đã ghi, có thể ít hơn `n` (socket/pipe) |
| `close(fd)` | `0` hoặc `-1` |

`readn`: lặp `read(fd, buf + got, n - got)` cho tới đủ `n` hoặc `read` trả `0`. Cùng tư duy với `recv`: TCP là luồng byte, không có ranh giới thông điệp.
