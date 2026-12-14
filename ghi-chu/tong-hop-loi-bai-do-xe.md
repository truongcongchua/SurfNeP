# Tổng hợp lỗi: server bãi đỗ xe (TCP + pthread)

File code: `problems/server.c`. Ghi lại các lỗi trong bản tự viết đầu tiên, cách đã sửa, và bài học rút ra.

---

## A. Lỗi trong bản code đầu tiên

### 1. Truyền chuỗi vào hàm nhận số

```c
int x = park(tok[1]);        // tok[1] là chuỗi "5", park nhận int
```

- **Vấn đề:** C không tự đổi `"5"` thành `5`. Nó lấy **địa chỉ** của chuỗi (một số rất lớn), nên `park` không bao giờ tìm thấy chỗ. gcc chỉ cảnh báo `int-conversion`, vẫn biên dịch được, nên rất dễ bỏ sót.
- **Đã sửa:** viết `doc_so_cho` (giống `doc_so_luong` ở bài đặt hàng): kiểm tra từng ký tự là chữ số, đổi bằng `atoi`, kiểm tra khoảng 1–20, rồi trả về chỉ số 0–19 (hoặc `-1` nếu sai).
- **Bài học:** đọc kỹ cảnh báo của gcc. `makes integer from pointer` gần như luôn là lỗi thật.

### 2. Mã trả về trùng với dữ liệu hợp lệ

```c
int park(int x){
    ... parking_status[x] = 1; return i;   // thành công trả i (0..19)
    ... return 2;                          // chỗ bận trả 2
}
```

- **Vấn đề:** đỗ thành công vào ô 2 cũng trả `2`, nên bị hiểu là "chỗ bận". `leave` cũng mắc lỗi y hệt.
- **Đã sửa:** thành công trả `0`, lỗi trả **số âm** (`-1`, `-2`). Số âm không bao giờ trùng chỉ số mảng.
- **Bài học:** mã lỗi phải nằm ngoài miền giá trị hợp lệ.

### 3. Vòng `for` thừa để tìm ô đã biết

```c
for(int i = 0; i < 20; i++){ if(i == x && ...) ... }
```

- **Vấn đề:** không sai, nhưng đã có `x` thì truy cập thẳng `parking_status[x]`.
- **Đã sửa:** bỏ vòng lặp.

### 4. Câu trả lời sau ghi đè câu trước

```c
if(x == 2){ sprintf(out, "409 CONFLICT\n"); }
if(x == -1){ sprintf(out, "400 BAD_REQUEST\n"); }
sprintf(out, "200 OK\n");       // luôn chạy
```

- **Vấn đề:** dòng cuối luôn chạy, nên mọi PARK/LEAVE đều trả `200 OK`.
- **Lần sửa thứ nhất (vẫn sai):** thêm `else` vào sau `if(x == -1)`. Nhưng `else` chỉ gắn với `if` **ngay trên nó**, nên khi `x == 2` vẫn bị ghi đè thành `200 OK`.
- **Đã sửa:** dùng một chuỗi `if / else if / else`, và `return 0;` ở cuối khối.
- **Bài học:** các trường hợp loại trừ nhau thì viết thành **một** chuỗi `if / else if / else`, không viết nhiều `if` rời.

### 5. Thiếu `return` ở cuối khối lệnh

- **Vấn đề:** khối PARK và MY_SLOT không có `return`, nên chương trình chạy tiếp xuống các khối bên dưới. Kết hợp với lỗi 6, PARK chạy xong lại chạy luôn phần LEAVE.
- **Đã sửa:** mỗi khối lệnh kết thúc bằng `return 0;`.

### 6. Chép dán quên đổi tên lệnh

```c
//LEAVE
if((strcmp(tok[0], "PARK") == 0) && n == 2){   // phải là "LEAVE"
```

- **Vấn đề:** `PARK 5` vừa đỗ xong thì trả chỗ luôn. Lệnh `LEAVE` thật thì không bao giờ được xử lý, luôn rơi vào `400`.
- **Đã sửa:** đổi thành `"LEAVE"`.
- **Bài học:** sau khi chép dán một khối, soát lại **dòng điều kiện đầu tiên** trước tiên.

### 7. Chỉ lưu 0/1, không biết ai đỗ

```c
int parking_status[20] = {0};   // 0 = trống, 1 = có xe
```

- **Vấn đề:** không làm được 3 yêu cầu của đề: chỉ LEAVE chỗ của mình, mỗi tài khoản một chỗ, và MY_SLOT.
- **Đã sửa:** giữ tên mảng, đổi ý nghĩa: ô chứa **chỉ số tài khoản + 1** (vì `0` đã dùng để chỉ "trống", nên vẫn giữ được `= {0}`).
  - `park(s, tk)`: kiểm tra tài khoản chưa đỗ chỗ nào và chỗ đang trống, rồi ghi `tk + 1`.
  - `leave(s, tk)`: chỉ trả được khi `parking_status[s] == tk + 1`.
  - `my_slot(tk)`: tìm ô có giá trị `tk + 1`, trả số chỗ (`i + 1`).
- **Bài học:** muốn kiểm tra quyền sở hữu thì phải lưu **chủ sở hữu**, không chỉ lưu "có hay không".

### 8. MY_SLOT in sai thứ

```c
sprintf(out, "200 OK %d\n", *da_dang_nhap + 1);
```

- **Vấn đề:** in **số thứ tự tài khoản**, không phải chỗ đỗ. `user05` luôn nhận `200 OK 5`.
- **Đã sửa:** khóa, gọi `my_slot`, mở khóa, rồi in kết quả. Chưa đỗ thì trả lỗi.

### 9. LIST: sai kiểu dữ liệu và sai định dạng

```c
char status = " ";
status = "FREE";
len += sprintf(out + len, "%d:%d,", i, status);
sprintf(out + len, "END\n");
```

| Lỗi | Sửa |
|---|---|
| `char` chỉ chứa **một ký tự**, không chứa được chuỗi | `const char *status = "FREE";` |
| In chuỗi bằng `%d` | `%s` |
| In `i` (0–19) | `i + 1` |
| `parking_status[i] == 1` (sau khi đổi lỗi 7 thì sai) | `!= 0` |
| `"200 OK\n"` làm danh sách rơi xuống dòng thứ hai | `"200 OK "` |
| Dấu phẩy thừa sau chỗ 20 | `if(i < 19)` mới thêm `,` |
| `END` (đề không có) | chỉ `\n` |

- **Bài học:** đọc kỹ định dạng mẫu trong đề, đặc biệt là xuống dòng, dấu cách và dấu phẩy cuối.

### 10. LOGIN: cho nhiều client dùng chung một tài khoản

- **Vấn đề:** `da_dang_nhap` là biến **riêng** của từng luồng, nên luồng B không thể biết luồng A đã đăng nhập `user01`. Ngoài ra code trả `403`, mã không có trong đề.
- **Đã sửa:**
  - Thêm mảng toàn cục `int dang_online[32]`.
  - Khi LOGIN: khóa → đọc `dang_online[i]` → nếu đang `0` thì đặt `1` → mở khóa. Đọc và đặt nằm trong **cùng một lần khóa**.
  - Kết nối đã đăng nhập mà LOGIN tiếp thì từ chối, để không mất dấu tài khoản cũ trong `dang_online`.
- **Bài học:** biến cục bộ là trạng thái **của một kết nối**. Muốn mọi kết nối cùng thấy thì phải dùng biến toàn cục và khóa.

### 11. Không giải phóng tài khoản và chỗ đỗ khi client rời đi

```c
pthread_mutex_lock(&mtx);
so_client--;
pthread_mutex_unlock(&mtx);
```

- **Vấn đề:** client QUIT hoặc mất kết nối thì tài khoản bị kẹt "đang online" mãi, và chỗ đỗ bị giữ mãi.
- **Đã sửa:** trong cùng lần khóa đó, nếu `da_dang_nhap != -1` thì đặt `dang_online[da_dang_nhap] = 0` và xóa ô có giá trị `da_dang_nhap + 1`.
- **Bài học:** đặt mọi việc dọn dẹp **ngay sau vòng `while`** trong `phuc_vu`. Cả QUIT lẫn mất kết nối đều đi qua đó, nên chỉ cần viết một lần.

### 12. Hàm `int` rỗng không có `return`

```c
int my_slot(const char *ten){ }
```

- **Vấn đề:** gcc cảnh báo `control reaches end of non-void function`. Nếu gọi hàm này thì giá trị trả về là rác.
- **Đã sửa:** viết lại hàm, nhận chỉ số tài khoản.

### 13. (Không sai) `sprintf` để chép chuỗi trong `dang_nhap`

```c
sprintf(mau1, user[i].username);
```

- Chạy đúng với dữ liệu tự khai báo, chỉ thừa, và gcc cảnh báo `format not a string literal`.
- Cần nhớ: kích thước `mau1`/`mau2` không được nhỏ hơn `username`/`mk`, nếu không sẽ ghi tràn.

---

## B. Lỗi phát sinh trong lúc sửa

### 14. Gọi tên hàm không có trong file

```c
int y = doc_so_luong(tok[1]);    // hàm của bài đặt hàng, file này đặt tên doc_so_cho
```

- **Bài học:** khi chép logic từ bài khác sang, kiểm tra tên hàm có tồn tại trong file hiện tại không. gcc báo `implicit declaration`.

### 15. Lệch chỉ số 1–20 và 0–19

- **Vấn đề:** `doc_so_cho` kiểm tra `0 <= so <= 19`, nhưng người dùng gõ theo đề là 1–20. Kết quả là `PARK 20` bị `400`, `PARK 0` được chấp nhận, và `PARK 1` đỗ nhầm vào chỗ 2.
- **Đã sửa:** kiểm tra `1–20`, trả `so - 1`, khi in ra thì `+ 1`.
- **Bài học:** chọn một quy ước: **trừ 1 lúc đọc vào, cộng 1 lúc in ra**, và làm đủ cả hai đầu.

### 16. `return` khi đang giữ khóa

- Đọc số chỗ và `return` khi lỗi phải đặt **trước** `pthread_mutex_lock`. Nếu `return` sau khi khóa mà quên mở khóa, mọi client khác sẽ treo ở `pthread_mutex_lock`.
- Cách an toàn: trong lúc khóa chỉ gọi `park`/`leave` và lưu kết quả vào biến `x`. Mở khóa xong mới ghi `out` và `return`.

---

## C. Chưa sửa: khác biệt với đề `mock-parking-tcp` trên web

Bộ chấm báo 0/91 vì đề trên web quy định chi tiết hơn đề gốc.

| # | Đề trên web yêu cầu | Code hiện tại |
|---|---|---|
| 1 | **Không có lời chào**, client gửi lệnh trước (lý do sai cả 91 test) | `gui(fd, "200 OK\n")` ở đầu `phuc_vu` |
| 2 | Mật khẩu `123456` | `"1"`, `mk[2]` không đủ chỗ |
| 3 | `401 UNAUTHORIZED BAD_CREDENTIALS` / `NOT_LOGGED_IN` | `401 UNAUTHORIZED` |
| 4 | `409 CONFLICT ALREADY_LOGGED_IN` / `ACCOUNT_IN_USE` / `ALREADY_PARKED` / `SLOT_FREE` / `NOT_YOUR_SLOT` | `409 CONFLICT` không đuôi |
| 5 | MY_SLOT chưa đỗ: `200 OK NONE` | `409 CONFLICT` |
| 6 | Kết nối thứ 33: `500 SERVER_ERROR SERVER_BUSY` | `503 SERVER_BUSY` |
| 7 | Thứ tự PARK/LEAVE: `400` → `401` | kiểm tra `401` trước |
| 8 | Thứ tự LOGIN: `401` → `409 ALREADY_LOGGED_IN` → `409 ACCOUNT_IN_USE` | kiểm tra "đã đăng nhập" trước mật khẩu |
| 9 | `<slot>` cho phép 1–3 chữ số (`005`) | tối đa 2 chữ số |
| 10 | LEAVE phân biệt chỗ trống và chỗ người khác | `leave` chỉ trả một mã `-1` |

---

## D. Lỗi ở các bài trước

| Bài | Lỗi | Sửa |
|---|---|---|
| `tcp-echo` | Gọi `recv` một lần trước vòng `while` mà không gửi lại, nên mất tin đầu tiên | Bỏ lần `recv` đó, chỉ giữ vòng `while` |
| `tcp-echo` | `struct sockaddr_in addr;` không xóa về 0 | `struct sockaddr_in addr = {0};` |
| `tcp-echo` | Thiếu `SO_REUSEADDR`, chạy lại dễ bị `Address already in use` | `setsockopt(..., SO_REUSEADDR, ...)` trước `bind` |
| `mock-order-client` | Vòng đọc LIST chỉ `fflush`, thiếu `printf` nên không in các dòng sản phẩm và `END` | Thêm `printf("%s\n", dong);` trước `fflush` |
| `mock-order-client` | Thông báo usage ghi `<port> <ip>`, ngược với code | Sửa thành `<ip> <port>` |

---

## E. Quy tắc rút ra

1. **Mỗi lệnh một khối, mỗi khối kết thúc bằng `return`.** Các trường hợp loại trừ nhau dùng `if / else if / else`.
2. **Gán sẵn `out = "400 BAD_REQUEST"` ở đầu hàm.** Gặp lỗi cú pháp thì chỉ cần `return 0`.
3. **Mã lỗi là số âm,** không trùng với giá trị hợp lệ.
4. **Biến riêng một kết nối thì để cục bộ trong `phuc_vu`. Biến mọi kết nối cùng thấy thì để toàn cục và khóa.**
5. **Kiểm tra và sửa dữ liệu chung trong cùng một lần khóa.** Trong lúc khóa không ghi `out`, không `send`, không `return`.
6. **Dọn dẹp một lần, ngay sau vòng `while`** của `phuc_vu`: trả chỗ kết nối, tài khoản và tài nguyên.
7. **Đọc kỹ định dạng mẫu và thứ tự kiểm tra lỗi trong đề,** gồm có lời chào hay không, dấu cách, xuống dòng, đuôi mã lỗi.
8. **Đọc mọi cảnh báo của gcc** (`-Wall`). Phần lớn lỗi ở mục A đều đã có cảnh báo báo trước.
