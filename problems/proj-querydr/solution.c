// Đối soát đơn VERIFYING bằng API querydr của VNPAY (giả lập HTTP thường tới 127.0.0.1:<cổng>).
// ./reconcile <cổng> <now>; đọc orders.txt: <id> <giờ tạo> <số tiền> <trạng thái> <giờ lỗi đầu tiên hoặc ->
#include <arpa/inet.h>
#include <ctype.h>
#include <errno.h>
#include <poll.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#define REQUEST_TIMEOUT_MS 3000
#define GIVE_UP_SECONDS 900

static long monotonic_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000L + ts.tv_nsec / 1000000L;
}

// Gửi hết `size` byte trước `deadline`; false nếu lỗi hoặc quá hạn.
static bool send_all(int fd, const char *data, size_t size, long deadline) {
    size_t sent = 0;
    while (sent < size) {
        long left = deadline - monotonic_ms();
        struct pollfd p = { fd, POLLOUT, 0 };
        if (left <= 0 || poll(&p, 1, (int)left) <= 0) return false;
        ssize_t n = send(fd, data + sent, size - sent, MSG_NOSIGNAL);
        if (n <= 0) return false;
        sent += (size_t)n;
    }
    return true;
}

// Đọc thêm vào buf (còn chỗ `capacity - *used`) trước `deadline`; trả số byte đọc (0: đối phương đóng), -1: lỗi/quá hạn.
static ssize_t read_some(int fd, char *buf, size_t *used, size_t capacity, long deadline) {
    long left = deadline - monotonic_ms();
    struct pollfd p = { fd, POLLIN, 0 };
    if (left <= 0 || poll(&p, 1, (int)left) <= 0) return -1;
    ssize_t n = recv(fd, buf + *used, capacity - *used - 1, 0);
    if (n < 0) return -1;
    *used += (size_t)n;
    buf[*used] = '\0';
    return n;
}

// Lấy giá trị chuỗi của khóa `key` trong JSON phẳng ("key" : "value"); false nếu không có.
static bool json_string(const char *json, const char *key, char *out, size_t out_size) {
    char pattern[64];
    snprintf(pattern, sizeof(pattern), "\"%s\"", key);
    const char *p = strstr(json, pattern);
    if (p == NULL) return false;
    p += strlen(pattern);
    while (*p == ' ' || *p == '\t' || *p == '\r' || *p == '\n') p++;
    if (*p != ':') return false;
    p++;
    while (*p == ' ' || *p == '\t' || *p == '\r' || *p == '\n') p++;
    if (*p != '"') return false;
    p++;
    const char *end = strchr(p, '"');
    if (end == NULL || (size_t)(end - p) >= out_size) return false;
    memcpy(out, p, (size_t)(end - p));
    out[end - p] = '\0';
    return true;
}

typedef enum { RESULT_PAID, RESULT_FAILED, RESULT_EXPIRED, RESULT_ERROR } result_t;

// Một lần hỏi querydr. RESULT_ERROR: mọi lỗi mạng/giao thức (không kết nối được, quá 3 giây, đóng giữa chừng, JSON hỏng, HTTP != 200...).
static result_t query_vnpay(int port, long order_id, long created) {
    long deadline = monotonic_ms() + REQUEST_TIMEOUT_MS;
    int fd = socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0) return RESULT_ERROR;
    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_port = htons((uint16_t)port);
    inet_pton(AF_INET, "127.0.0.1", &addr.sin_addr);
    if (connect(fd, (struct sockaddr *)&addr, sizeof(addr)) != 0) {
        close(fd);
        return RESULT_ERROR;
    }
    char body[160], request[512];
    int body_len = snprintf(body, sizeof(body), "{\"vnp_Command\":\"querydr\",\"vnp_TxnRef\":\"%ld-%ld\"}", order_id, created);
    int request_len = snprintf(request, sizeof(request),
                               "POST /querydr HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n\r\n%s",
                               body_len, body);
    result_t result = RESULT_ERROR;
    char response[8192];
    size_t used = 0;
    response[0] = '\0';
    if (!send_all(fd, request, (size_t)request_len, deadline)) goto done;

    char *header_end = NULL;
    while ((header_end = strstr(response, "\r\n\r\n")) == NULL) {
        if (used >= sizeof(response) - 1 || read_some(fd, response, &used, sizeof(response), deadline) <= 0) goto done;
    }
    if (strncmp(response, "HTTP/1.", 7) != 0 || strncmp(response + 8, " 200", 4) != 0) goto done;
    long content_length = -1;
    for (char *line = strstr(response, "\r\n"); line != NULL && line < header_end; line = strstr(line + 2, "\r\n")) {
        if (strncasecmp(line + 2, "Content-Length:", 15) == 0) content_length = strtol(line + 17, NULL, 10);
    }
    if (content_length < 0 || (size_t)content_length > sizeof(response) - 1 - (size_t)(header_end + 4 - response)) goto done;
    char *json = header_end + 4;
    while ((size_t)(used - (size_t)(json - response)) < (size_t)content_length) {
        if (read_some(fd, response, &used, sizeof(response), deadline) <= 0) goto done;   // đóng giữa chừng hoặc quá 3 giây
    }
    json[content_length] = '\0';
    char response_code[16], transaction_status[16];
    if (!json_string(json, "vnp_ResponseCode", response_code, sizeof(response_code))) goto done;
    if (strcmp(response_code, "91") == 0) {
        result = RESULT_EXPIRED;   // VNPAY không có giao dịch này
    }
    else if (strcmp(response_code, "00") == 0 && json_string(json, "vnp_TransactionStatus", transaction_status, sizeof(transaction_status))) {
        if (strcmp(transaction_status, "00") == 0) result = RESULT_PAID;
        else if (strcmp(transaction_status, "01") == 0) result = RESULT_EXPIRED;   // chưa thanh toán xong
        else if (strcmp(transaction_status, "02") == 0) result = RESULT_FAILED;    // thất bại rõ ràng
    }
done:
    close(fd);
    return result;
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "Usage: %s <port> <now>\n", argv[0]);
        return 1;
    }
    int port = atoi(argv[1]);
    long now = atol(argv[2]);
    FILE *f = fopen("orders.txt", "r");
    if (f == NULL) return 1;
    char line[256];
    while (fgets(line, sizeof(line), f) != NULL) {
        long id, created, amount;
        char status[24], first_error[24];
        if (line[0] == '#' || sscanf(line, "%ld %ld %ld %23s %23s", &id, &created, &amount, status, first_error) != 5) continue;
        if (strcmp(status, "VERIFYING") != 0) continue;
        result_t r = query_vnpay(port, id, created);
        const char *new_status = "VERIFYING";
        char error_text[24];
        snprintf(error_text, sizeof(error_text), "-");
        if (r == RESULT_PAID) new_status = "PAID";
        else if (r == RESULT_FAILED) new_status = "FAILED";
        else if (r == RESULT_EXPIRED) new_status = "EXPIRED";
        else {
            long first = strcmp(first_error, "-") == 0 ? now : atol(first_error);
            snprintf(error_text, sizeof(error_text), "%ld", first);
            if (now - first >= GIVE_UP_SECONDS) new_status = "EXPIRED";
        }
        printf("%ld %s %s\n", id, new_status, error_text);
        fflush(stdout);
    }
    fclose(f);
    return 0;
}
