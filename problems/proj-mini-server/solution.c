// Lời giải mẫu proj-mini-server — sinh từ judge/proj/mini_server.c (tính năng: AUTH, HOLD, HTTP, LOG, NOTIFY, SEARCH, SIGN)
// Nguồn chung của các bài proj-* (server). KHÔNG chấm trực tiếp: judge/proj/build_solutions.py chọn các khối
// "//#if TÍNH_NĂNG ... //#endif" rồi sinh problems/proj-*/solution.c. Tính năng: LOG, AUTH, SEARCH, HOLD, NOTIFY, ...
#include <arpa/inet.h>
#include <ctype.h>
#include <errno.h>
#include <netinet/in.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>

#define MAX_CLIENTS 64
#define MAX_LINE_SIZE 4096
#define MAX_FIELD_COUNT 64
#define RECV_BUFFER_SIZE 8192
#define COMMAND_NAME_SIZE 16
#define LOG_REDACTED_SIZE (MAX_LINE_SIZE * 2)
#define SERVER_VERSION "1.0"
#define DEFAULT_HOLD_SECONDS 900

enum {
    S_OK = 0,
    S_BAD_SYNTAX = 300, S_UNKNOWN_COMMAND = 301, S_WRONG_FIELD_COUNT = 302, S_LINE_TOO_LONG = 303,
    S_NEED_HELLO = 304, S_NOT_AUTHENTICATED = 305, S_FORBIDDEN = 306, S_ALREADY_AUTHENTICATED = 307,
    S_SERVER_FULL = 903,
    S_TRUNCATED = 1002
};
typedef int status_t;

// ---------------------------------------------------------------- codec (bài proj-codec)
static int hex_value(int c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static status_t decode_field(char *field) {
    char *src = field, *dst = field;
    while (*src != '\0') {
        if (*src != '%') {
            *dst++ = *src++;
            continue;
        }
        if (!isxdigit((unsigned char)src[1]) || !isxdigit((unsigned char)src[2])) return S_BAD_SYNTAX;
        int value = hex_value(src[1]) * 16 + hex_value(src[2]);
        if (value == 0) return S_BAD_SYNTAX;
        *dst++ = (char)value;
        src += 3;
    }
    *dst = '\0';
    return S_OK;
}

static status_t codec_split(char *line, char *fields[], size_t max_fields, size_t *field_count) {
    size_t count = 0;
    char *field = line;
    while (1) {
        if (count == max_fields) return S_WRONG_FIELD_COUNT;
        fields[count++] = field;
        char *separator = strchr(field, '|');
        if (separator != NULL) *separator = '\0';
        status_t status = decode_field(field);
        if (status != S_OK) return status;
        if (separator == NULL) break;
        field = separator + 1;
    }
    *field_count = count;
    return S_OK;
}

static status_t codec_escape(const char *field, char *out, size_t out_size) {
    if (out_size == 0) return S_TRUNCATED;
    size_t length = 0;
    for (size_t i = 0; field[i] != '\0'; i++) {
        unsigned char c = (unsigned char)field[i];
        if (c == '%' || c == '|' || c < 0x20 || c == 0x7F) {
            if (length + 3 >= out_size) return S_TRUNCATED;
            snprintf(out + length, 4, "%%%02X", c);
            length += 3;
        }
        else {
            if (length + 1 >= out_size) return S_TRUNCATED;
            out[length++] = (char)c;
        }
    }
    out[length] = '\0';
    return S_OK;
}

static status_t codec_join(const char *const fields[], size_t field_count, char *out, size_t out_size, size_t *out_len) {
    size_t limit = out_size;
    if (limit > MAX_LINE_SIZE + 1) limit = MAX_LINE_SIZE + 1;
    size_t length = 0;
    for (size_t i = 0; i < field_count; i++) {
        if (i > 0) {
            if (length + 1 >= limit) return S_LINE_TOO_LONG;
            out[length++] = '|';
        }
        if (codec_escape(fields[i], out + length, limit - length) != S_OK) return S_LINE_TOO_LONG;
        length += strlen(out + length);
    }
    if (length + 1 >= limit) return S_LINE_TOO_LONG;
    out[length++] = '\n';
    out[length] = '\0';
    *out_len = length;
    return S_OK;
}

// ---------------------------------------------------------------- framer (bài proj-framer)
typedef struct {
    char buffer[RECV_BUFFER_SIZE];
    size_t buffered_length;
    bool is_discarding_long_line;
    bool strip_cr;
} framer_t;

typedef enum { FRAMER_LINE_READY, FRAMER_NEED_MORE_DATA, FRAMER_LINE_TOO_LONG } framer_result_t;

static void remove_leading_bytes(framer_t *framer, size_t count) {
    framer->buffered_length -= count;
    memmove(framer->buffer, framer->buffer + count, framer->buffered_length);
}

static bool discard_through_newline(framer_t *framer) {
    char *newline = memchr(framer->buffer, '\n', framer->buffered_length);
    if (newline == NULL) {
        framer->buffered_length = 0;
        return false;
    }
    remove_leading_bytes(framer, (size_t)(newline - framer->buffer) + 1);
    framer->is_discarding_long_line = false;
    return true;
}

static void framer_init(framer_t *framer, bool strip_cr) {
    framer->buffered_length = 0;
    framer->is_discarding_long_line = false;
    framer->strip_cr = strip_cr;
}

static size_t framer_free_size(const framer_t *framer) { return RECV_BUFFER_SIZE - framer->buffered_length; }

static status_t framer_feed(framer_t *framer, const char *data, size_t data_size) {
    if (data_size > framer_free_size(framer)) return S_TRUNCATED;
    memcpy(framer->buffer + framer->buffered_length, data, data_size);
    framer->buffered_length += data_size;
    return S_OK;
}

static framer_result_t framer_next_line(framer_t *framer, char *line, size_t *line_length) {
    if (framer->is_discarding_long_line) {
        if (!discard_through_newline(framer)) return FRAMER_NEED_MORE_DATA;
    }
    size_t search_size = framer->buffered_length;
    if (search_size > MAX_LINE_SIZE) search_size = MAX_LINE_SIZE;
    char *newline = memchr(framer->buffer, '\n', search_size);
    if (newline == NULL) {
        if (framer->buffered_length < MAX_LINE_SIZE) return FRAMER_NEED_MORE_DATA;
        framer->is_discarding_long_line = true;
        discard_through_newline(framer);
        return FRAMER_LINE_TOO_LONG;
    }
    size_t length = (size_t)(newline - framer->buffer);
    size_t consumed = length + 1;
    if (framer->strip_cr && length > 0 && framer->buffer[length - 1] == '\r') length--;
    memcpy(line, framer->buffer, length);
    line[length] = '\0';
    *line_length = length;
    remove_leading_bytes(framer, consumed);
    return FRAMER_LINE_READY;
}

// ---------------------------------------------------------------- cấu hình
static int g_port = 0;
static int g_max_clients = MAX_CLIENTS;
static int g_hold_seconds = DEFAULT_HOLD_SECONDS;
static const char *g_log_path = "server.log";
static long g_fixed_now = 0;   // 0: dùng đồng hồ thật cho kiểm tra chuyến bay

static int parse_hold_seconds(const char *text) {
    if (text == NULL) return DEFAULT_HOLD_SECONDS;
    char *end;
    errno = 0;
    long value = strtol(text, &end, 10);
    if (errno != 0 || end == text || *end != '\0' || value < 1 || value > 86400) return DEFAULT_HOLD_SECONDS;
    return (int)value;
}

static long flight_now(void) { return g_fixed_now != 0 ? g_fixed_now : (long)time(NULL); }

// ---------------------------------------------------------------- kết nối
typedef enum { STATE_CONNECTED, STATE_READY, STATE_AUTHENTICATED } session_state_t;

typedef struct {
    bool in_use;                  // giữ bởi clients_mutex
    int fd;
    char peer[48];
    session_state_t state;
    int user;                     // chỉ số tài khoản, -1 nếu chưa đăng nhập
    bool should_close;
    bool open;                    // còn gửi được; giữ bởi send_mutex
    pthread_mutex_t send_mutex;   // mọi thao tác gửi (kể cả tin đẩy của luồng khác) đều qua đây
} client_t;

static client_t clients[MAX_CLIENTS];
static int active_clients = 0;
static pthread_mutex_t clients_mutex = PTHREAD_MUTEX_INITIALIZER;

static bool send_all(int fd, const char *data, size_t size) {
    size_t sent = 0;
    while (sent < size) {
        ssize_t n = send(fd, data + sent, size - sent, MSG_NOSIGNAL);
        if (n <= 0) return false;
        sent += (size_t)n;
    }
    return true;
}

// ---------------------------------------------------------------- log (bài proj-log-redact, proj-log-server)
typedef struct {
    const char *command;
    bool is_response;
    size_t field_index;
} redact_rule_t;

static const redact_rule_t REDACT_RULES[] = {
    { "REGISTER", false, 4 }, { "LOGIN", false, 3 }, { "RESUME", false, 2 },
    { "LOGIN", true, 7 }, { "RESUME", true, 7 }, { "PAY", true, 4 }, { "TICKET", true, 7 }
};
#define BOOK_FIRST_DOCUMENT_INDEX 9
#define BOOK_PASSENGER_FIELD_COUNT 5

static FILE *log_file = NULL;
static pthread_mutex_t log_mutex = PTHREAD_MUTEX_INITIALIZER;

static void log_init(const char *path) {
    pthread_mutex_lock(&log_mutex);
    log_file = path != NULL ? fopen(path, "a") : NULL;
    pthread_mutex_unlock(&log_mutex);
}

static void format_timestamp(char *out, size_t out_size) {
    time_t now = time(NULL);
    struct tm local;
    localtime_r(&now, &local);
    char base[32];
    strftime(base, sizeof(base), "%Y-%m-%dT%H:%M:%S", &local);
    long offset = local.tm_gmtoff;
    char sign = '+';
    if (offset < 0) {
        sign = '-';
        offset = -offset;
    }
    snprintf(out, out_size, "%s%c%02ld:%02ld", base, sign, offset / 3600, (offset % 3600) / 60);
}

static void write_line(const char *body) {
    char timestamp[40];
    format_timestamp(timestamp, sizeof(timestamp));
    pthread_mutex_lock(&log_mutex);
    FILE *out = log_file != NULL ? log_file : stderr;
    fprintf(out, "%s %s\n", timestamp, body);
    fflush(out);
    pthread_mutex_unlock(&log_mutex);
}

static void log_info(const char *format, ...) __attribute__((format(printf, 1, 2)));
static void log_info(const char *format, ...) {
    char body[512];
    va_list args;
    va_start(args, format);
    vsnprintf(body, sizeof(body), format, args);
    va_end(args);
    write_line(body);
}

static void log_extract_command(const char *line, char *out, size_t out_size) {
    size_t length = 0, position = 0;
    while (line[position] != '\0' && line[position] != '|' && length + 1 < out_size) {
        char c = line[position];
        if (c == '%' && isxdigit((unsigned char)line[position + 1]) && isxdigit((unsigned char)line[position + 2])) {
            int value = hex_value(line[position + 1]) * 16 + hex_value(line[position + 2]);
            if (value == 0) break;
            c = (char)value;
            position += 2;
        }
        out[length++] = c;
        position++;
    }
    out[length] = '\0';
}

static bool is_ok_response(const char *line) {
    const char *first = strchr(line, '|');
    if (first == NULL) return false;
    const char *second = strchr(first + 1, '|');
    if (second == NULL) return false;
    if (strncmp(second + 1, "100", 3) != 0) return false;
    return second[4] == '|' || second[4] == '\0';
}

static bool is_sensitive_field(const char *command, bool is_response, bool is_ok, size_t index) {
    if (is_response && !is_ok) return false;
    if (!is_response && strcasecmp(command, "BOOK") == 0) {
        return index >= BOOK_FIRST_DOCUMENT_INDEX && (index - BOOK_FIRST_DOCUMENT_INDEX) % BOOK_PASSENGER_FIELD_COUNT == 0;
    }
    for (size_t i = 0; i < sizeof(REDACT_RULES) / sizeof(REDACT_RULES[0]); i++) {
        const redact_rule_t *rule = &REDACT_RULES[i];
        if (rule->is_response == is_response && rule->field_index == index && strcasecmp(rule->command, command) == 0) return true;
    }
    return false;
}

static bool append_text(char *out, size_t out_size, size_t *length, const char *text, size_t text_length) {
    if (*length + text_length >= out_size) return false;
    memcpy(out + *length, text, text_length);
    *length += text_length;
    out[*length] = '\0';
    return true;
}

static void log_redact(const char *command, bool is_response, const char *line, char *out, size_t out_size) {
    out[0] = '\0';
    bool is_ok = is_response && is_ok_response(line);
    size_t length = 0, index = 0;
    const char *field = line;
    while (1) {
        const char *separator = strchr(field, '|');
        size_t field_length = separator == NULL ? strlen(field) : (size_t)(separator - field);
        bool mask = field_length > 0 && is_sensitive_field(command, is_response, is_ok, index);
        bool fit = mask ? append_text(out, out_size, &length, "***", 3) : append_text(out, out_size, &length, field, field_length);
        if (!fit) {
            snprintf(out, out_size, "%s|***", command);
            return;
        }
        if (separator == NULL) break;
        if (!append_text(out, out_size, &length, "|", 1)) {
            snprintf(out, out_size, "%s|***", command);
            return;
        }
        field = separator + 1;
        index++;
    }
}

static void log_message(int fd, const char *peer, bool is_send, const char *command, const char *line) {
    char safe[LOG_REDACTED_SIZE];
    log_redact(command, is_send, line, safe, sizeof(safe));
    size_t length = strlen(safe);
    while (length > 0 && (safe[length - 1] == '\n' || safe[length - 1] == '\r')) safe[--length] = '\0';
    for (size_t i = 0; i < length; i++) {
        unsigned char c = (unsigned char)safe[i];
        if (c < 0x20 || c == 0x7F) safe[i] = '?';
    }
    char body[LOG_REDACTED_SIZE + 128];
    snprintf(body, sizeof(body), "fd=%d %s %s %s", fd, peer, is_send ? "SEND" : "RECV", safe);
    write_line(body);
}

// ---------------------------------------------------------------- gửi phản hồi
typedef struct {
    const char *id;
    const char *command;
} request_t;

static void conn_send(client_t *client, const char *data, size_t size) {
    pthread_mutex_lock(&client->send_mutex);
    if (client->open && !send_all(client->fd, data, size)) client->should_close = true;
    pthread_mutex_unlock(&client->send_mutex);
}

#define MAX_EXTRA_FIELDS 12

static void send_response(client_t *client, const request_t *request, int code, const char *text, const char *const extra[], size_t extra_count) {
    char code_text[8];
    snprintf(code_text, sizeof(code_text), "%d", code);
    const char *parts[4 + MAX_EXTRA_FIELDS] = { "RES", request->id, code_text, text };
    for (size_t i = 0; i < extra_count && i < MAX_EXTRA_FIELDS; i++) parts[4 + i] = extra[i];
    char line[MAX_LINE_SIZE + 1];
    size_t length;
    if (codec_join(parts, 4 + extra_count, line, sizeof(line), &length) != S_OK) return;
    log_message(client->fd, client->peer, true, request->command, line);
    conn_send(client, line, length);
}

static void send_error(client_t *client, const request_t *request, int code, const char *text) {
    send_response(client, request, code, text, NULL, 0);
}

// ---------------------------------------------------------------- phiên và lệnh nền
// Tài khoản và phiên giữ trong bộ nhớ (project thật: SQLite + PBKDF2). Tài khoản 0 là quản trị viên có sẵn.
#define MAX_ACCOUNTS 4096
typedef struct {
    char username[33];
    char email[255];
    char phone[21];
    char password[129];
    bool is_admin;
    char token[33];
    bool token_valid;
    client_t *owner;   // kết nối đang đăng nhập bằng tài khoản này (NULL: không có)
} account_t;

static account_t accounts[MAX_ACCOUNTS];
static int account_count = 0;
static pthread_mutex_t auth_mutex = PTHREAD_MUTEX_INITIALIZER;

static bool is_valid_username(const char *username) {
    size_t len = strlen(username);
    if (len < 4 || len > 32) return false;
    for (size_t i = 0; i < len; i++)
        if (!isalnum((unsigned char)username[i])) return false;
    return true;
}

static bool is_printable_password(const char *password) {
    for (size_t i = 0; password[i] != '\0'; i++) {
        unsigned char ch = (unsigned char)password[i];
        if (ch < 0x21 || ch > 0x7E) return false;
    }
    return true;
}

static bool is_valid_email(const char *email) {
    size_t len = strlen(email);
    if (len < 3 || len >= 255) return false;
    const char *at = strchr(email, '@');
    if (at == NULL || at == email || strchr(at + 1, '@') != NULL) return false;
    const char *dot = strchr(at + 1, '.');
    if (dot == NULL || dot == at + 1 || dot[1] == '\0') return false;
    for (size_t i = 0; i < len; i++)
        if (isspace((unsigned char)email[i])) return false;
    return true;
}

static bool is_valid_phone(const char *phone) {
    size_t len = strlen(phone);
    if (len > 20) return false;
    for (size_t i = 0; i < len; i++)
        if (!isdigit((unsigned char)phone[i]) && !(i == 0 && phone[i] == '+')) return false;
    return true;
}

static void make_token(char *out) {
    unsigned char bytes[16];
    FILE *f = fopen("/dev/urandom", "rb");
    if (f == NULL || fread(bytes, 1, sizeof(bytes), f) != sizeof(bytes)) {
        for (size_t i = 0; i < sizeof(bytes); i++) bytes[i] = (unsigned char)(rand() >> 4);
    }
    if (f != NULL) fclose(f);
    for (size_t i = 0; i < sizeof(bytes); i++) snprintf(out + i * 2, 3, "%02x", bytes[i]);
}

static void auth_init(void) {
    snprintf(accounts[0].username, sizeof(accounts[0].username), "admin");
    snprintf(accounts[0].email, sizeof(accounts[0].email), "admin@example.com");
    snprintf(accounts[0].password, sizeof(accounts[0].password), "Admin@12345");
    accounts[0].is_admin = true;
    account_count = 1;
}

// Gọi khi đang giữ auth_mutex: đẩy kết nối cũ ra (PUSH rồi shutdown để luồng đó thoát khỏi recv).
static void kick_client(client_t *old) {
    const char *line = "PUSH|SESSION|KICKED|Tai khoan dang nhap o noi khac\n";
    pthread_mutex_lock(&old->send_mutex);
    if (old->open) {
        send(old->fd, line, strlen(line), MSG_NOSIGNAL | MSG_DONTWAIT);
        shutdown(old->fd, SHUT_RDWR);
    }
    pthread_mutex_unlock(&old->send_mutex);
    log_info("fd=%d KICKED", old->fd);
}

// Gọi khi đang giữ auth_mutex.
static void open_session(int index, client_t *client) {
    account_t *a = &accounts[index];
    if (a->owner != NULL && a->owner != client) kick_client(a->owner);
    a->owner = client;
    make_token(a->token);
    a->token_valid = true;
    client->user = index;
}

static void auth_disconnect(client_t *client) {
    pthread_mutex_lock(&auth_mutex);
    if (client->user >= 0 && accounts[client->user].owner == client) accounts[client->user].owner = NULL;
    client->user = -1;
    pthread_mutex_unlock(&auth_mutex);
}

// ---------------------------------------------------------------- chuyến bay (bài proj-search)
// flights.txt: <id> <hãng> <số hiệu> <từ> <đến> <giờ đi unix> <số phút> <trạng thái> <ghế phổ thông> <giá phổ thông> <ghế thương gia> <giá thương gia> <ghế đã có người, cách nhau dấu phẩy hoặc ->
#define MAX_FLIGHTS 512
#define MAX_ROWS 200
typedef struct {
    int id;
    char airline[3];
    char number[9];
    char from[4], to[4];
    long depart;
    int minutes;
    char status[16];
    int econ_total, econ_price, bus_total, bus_price;
    char taken[1024];
    bool held_econ[512], held_bus[64];   // ghế đang được giữ bởi đơn HOLD (chỉ số k từ 1)
} flight_t;

static flight_t flights[MAX_FLIGHTS];
static int flight_count = 0;
static pthread_mutex_t flights_mutex = PTHREAD_MUTEX_INITIALIZER;

static const char *airline_name(const char *code) {
    if (strcmp(code, "VN") == 0) return "Vietnam Airlines";
    if (strcmp(code, "VJ") == 0) return "Vietjet Air";
    if (strcmp(code, "VU") == 0) return "Vietravel Airlines";
    return code;
}

static void load_flights(const char *path) {
    FILE *f = fopen(path, "r");
    if (f == NULL) return;
    char line[2048];
    while (fgets(line, sizeof(line), f) != NULL && flight_count < MAX_FLIGHTS) {
        if (line[0] == '#' || line[0] == '\n') continue;
        flight_t *fl = &flights[flight_count];
        char taken[1024] = "-";
        int n = sscanf(line, "%d %2s %8s %3s %3s %ld %d %15s %d %d %d %d %1023s", &fl->id, fl->airline, fl->number, fl->from, fl->to,
                       &fl->depart, &fl->minutes, fl->status, &fl->econ_total, &fl->econ_price, &fl->bus_total, &fl->bus_price, taken);
        if (n < 12) continue;
        snprintf(fl->taken, sizeof(fl->taken), "%s", strcmp(taken, "-") == 0 ? "" : taken);
        flight_count++;
    }
    fclose(f);
}

static void seat_name(bool business, int k, char *out) {   // k = 1, 2, ...
    if (business) snprintf(out, 8, "%d%c", (k - 1) / 4 + 1, "ACDF"[(k - 1) % 4]);
    else snprintf(out, 8, "%d%c", (k - 1) / 6 + 10, "ABCDEF"[(k - 1) % 6]);
}

static bool seat_taken(const flight_t *fl, const char *seat) {
    size_t len = strlen(seat);
    const char *p = fl->taken;
    while (*p != '\0') {
        const char *comma = strchr(p, ',');
        size_t part = comma == NULL ? strlen(p) : (size_t)(comma - p);
        if (part == len && strncmp(p, seat, len) == 0) return true;
        if (comma == NULL) break;
        p = comma + 1;
    }
    return false;
}

// Ghế không còn trống: đã có người (file) hoặc đang bị giữ. Server không phân biệt "đang giữ" với "đã bán".
static bool seat_unavailable(const flight_t *fl, bool business, int k, const char *seat) {
    if (seat_taken(fl, seat)) return true;
    if (business ? fl->held_bus[k] : fl->held_econ[k]) return true;
    return false;
}

static int free_seats(const flight_t *fl, bool business) {
    int total = business ? fl->bus_total : fl->econ_total, free_count = 0;
    char seat[8];
    for (int k = 1; k <= total; k++) {
        seat_name(business, k, seat);
        if (!seat_unavailable(fl, business, k, seat)) free_count++;
    }
    return free_count;
}

static bool is_airport(const char *s) {
    return strlen(s) == 3 && isupper((unsigned char)s[0]) && isupper((unsigned char)s[1]) && isupper((unsigned char)s[2]);
}

static long days_from_civil(int y, int m, int d) {
    y -= m <= 2;
    long era = (y >= 0 ? y : y - 399) / 400;
    long yoe = y - era * 400;
    long doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
    long doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    return era * 146097 + doe - 719468;
}

// "YYYY-MM-DD" -> số ngày từ 1970-01-01; false nếu sai khuôn hoặc không có ngày đó trong lịch.
static bool parse_date(const char *s, long *day) {
    if (strlen(s) != 10 || s[4] != '-' || s[7] != '-') return false;
    for (int i = 0; i < 10; i++)
        if (i != 4 && i != 7 && !isdigit((unsigned char)s[i])) return false;
    int y = atoi(s), m = atoi(s + 5), d = atoi(s + 8);
    static const int dim[] = { 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31 };
    if (y < 1970 || m < 1 || m > 12 || d < 1) return false;
    int max = dim[m - 1] + (m == 2 && (y % 4 == 0 && (y % 100 != 0 || y % 400 == 0)));
    if (d > max) return false;
    *day = days_from_civil(y, m, d);
    return true;
}

static bool is_class(const char *s, bool *business) {
    if (strcmp(s, "ECONOMY") == 0) { *business = false; return true; }
    if (strcmp(s, "BUSINESS") == 0) { *business = true; return true; }
    return false;
}

static bool is_passenger_count(const char *s, int *n) {
    if (strlen(s) != 1 || s[0] < '1' || s[0] > '9') return false;
    *n = s[0] - '0';
    return true;
}

static long today_vn(void) { return (flight_now() + 25200) / 86400; }

static bool eligible(const flight_t *fl, const char *from, const char *to, long day, int n, bool business, const char *airline) {
    if (strcmp(fl->from, from) != 0 || strcmp(fl->to, to) != 0) return false;
    if (strcmp(fl->status, "SCHEDULED") != 0 && strcmp(fl->status, "DELAYED") != 0) return false;
    if ((fl->depart + 25200) / 86400 != day) return false;
    if (fl->depart < flight_now() + 3 * 3600) return false;
    if (airline[0] != '\0' && strcmp(fl->airline, airline) != 0) return false;
    return free_seats(fl, business) >= n;
}

// khóa sắp xếp: 0 PRICE, 1 DURATION, 2 DEPART
static int compare_flights(const flight_t *a, const flight_t *b, int mode, bool business) {
    long pa = business ? a->bus_price : a->econ_price, pb = business ? b->bus_price : b->econ_price;
    if (mode == 0 && pa != pb) return pa < pb ? -1 : 1;
    if (mode == 1 && a->minutes != b->minutes) return a->minutes < b->minutes ? -1 : 1;
    if (a->depart != b->depart) return a->depart < b->depart ? -1 : 1;
    return a->id < b->id ? -1 : (a->id > b->id);
}

// Thêm một dòng đã thoát/ghép vào bộ đệm trả lời. Trả false nếu không ghép được.
static bool append_row(char *buffer, size_t capacity, size_t *used, const char *const parts[], size_t count) {
    char line[MAX_LINE_SIZE + 1];
    size_t length;
    if (codec_join(parts, count, line, sizeof(line), &length) != S_OK || *used + length >= capacity) return false;
    memcpy(buffer + *used, line, length);
    *used += length;
    return true;
}

static void send_list(client_t *client, const request_t *request, const char *text, const char *const head_extra[], size_t head_count,
                      char *rows, size_t rows_len, size_t n) {
    char count[16], head_line[MAX_LINE_SIZE + 1], code[8] = "101";
    snprintf(count, sizeof(count), "%zu", n);
    const char *parts[4 + 1 + 4] = { "RES", request->id, code, text, count };
    for (size_t i = 0; i < head_count && i < 4; i++) parts[5 + i] = head_extra[i];
    size_t head_length;
    if (codec_join(parts, 5 + head_count, head_line, sizeof(head_line), &head_length) != S_OK) return;
    char *all = malloc(head_length + rows_len + 1);
    if (all == NULL) return;
    memcpy(all, head_line, head_length);
    memcpy(all + head_length, rows, rows_len);
    all[head_length + rows_len] = '\0';
    log_message(client->fd, client->peer, true, request->command, head_line);
    conn_send(client, all, head_length + rows_len);   // một lần gửi: tin PUSH không chen vào giữa các dòng ROW
    free(all);
}

// ---------------------------------------------------------------- đơn giữ ghế, thông báo (bài proj-seat-hold)
#define MAX_ORDERS 4096
#define MAX_NOTIFICATIONS 8192
typedef struct {
    int id;
    int user;            // chỉ số tài khoản
    int flight;          // chỉ số trong flights[]
    bool business;
    int passengers;
    int seats[9];        // ghế k (từ 1) của từng hành khách
    long total, created, expires;
    char status[20];     // HOLD, PENDING_PAYMENT, VERIFYING, PAID, FAILED, EXPIRED
    char booking[7];
    int tickets;         // số vé đã cấp (chỉ khi PAID)
    long refund;         // số tiền phải hoàn (IPN thành công tới sau khi đơn đã EXPIRED/FAILED)
    bool late_recorded;  // đã ghi nhận khoản tiền tới muộn
} order_t;

typedef struct {
    int id;
    int user;
    char type[12];
    long time;
    bool read;
    char text[200];
} notification_t;

static order_t orders[MAX_ORDERS];
static int order_count = 0;
static notification_t notifications[MAX_NOTIFICATIONS];
static int notification_count = 0;

typedef struct {
    int user, order_id, notification_id;
    char status[20];
    char text[200];
} pending_push_t;

// Gọi khi đang giữ flights_mutex.
static int add_notification(int user, const char *type, const char *text) {
    if (notification_count >= MAX_NOTIFICATIONS) return 0;
    notification_t *n = &notifications[notification_count++];
    n->id = notification_count;
    n->user = user;
    snprintf(n->type, sizeof(n->type), "%s", type);
    n->time = (long)time(NULL);
    n->read = false;
    snprintf(n->text, sizeof(n->text), "%s", text);
    return n->id;
}

static void release_order_seats(order_t *o) {
    flight_t *fl = &flights[o->flight];
    for (int i = 0; i < o->passengers; i++) {
        if (o->business) fl->held_bus[o->seats[i]] = false;
        else fl->held_econ[o->seats[i]] = false;
    }
}

#define PUSH_QUEUE_SIZE 1024
static pending_push_t push_queue[PUSH_QUEUE_SIZE];
static int push_queue_length = 0;

// Gọi khi đang giữ flights_mutex: đơn HOLD quá hạn thành EXPIRED, nhả ghế, tạo thông báo và xếp tin PUSH vào hàng đợi
// (luồng nền mới là nơi gửi, để mọi tin đẩy đi qua cùng một đường).
static void sweep_orders(void) {
    long now = (long)time(NULL);
    for (int i = 0; i < order_count; i++) {
        order_t *o = &orders[i];
        if (strcmp(o->status, "HOLD") != 0 || o->expires > now) continue;
        snprintf(o->status, sizeof(o->status), "EXPIRED");
        release_order_seats(o);
        char text[200];
        snprintf(text, sizeof(text), "Đơn %d đã hết hạn giữ ghế", o->id);
        int nid = add_notification(o->user, "ORDER", text);
        if (push_queue_length < PUSH_QUEUE_SIZE) {
            pending_push_t *p = &push_queue[push_queue_length++];
            p->user = o->user;
            p->order_id = o->id;
            p->notification_id = nid;
            snprintf(p->status, sizeof(p->status), "EXPIRED");
            snprintf(p->text, sizeof(p->text), "%s", text);
        }
    }
}

// Đẩy một dòng cho kết nối đang đăng nhập của tài khoản (nếu có). Giữ auth_mutex trong lúc gửi để kết nối không bị đóng/tái dùng giữa chừng.
static void push_to_user(int user, const char *const parts[], size_t count) {
    char line[MAX_LINE_SIZE + 1];
    size_t length;
    if (codec_join(parts, count, line, sizeof(line), &length) != S_OK) return;
    pthread_mutex_lock(&auth_mutex);
    client_t *owner = accounts[user].owner;
    if (owner != NULL) conn_send(owner, line, length);
    pthread_mutex_unlock(&auth_mutex);
}

static void push_order_event(const pending_push_t *p) {
    char oid[16], nid[16];
    snprintf(oid, sizeof(oid), "%d", p->order_id);
    snprintf(nid, sizeof(nid), "%d", p->notification_id);
    const char *parts[] = { "PUSH", "ORDER", oid, p->status, nid, p->text };
    push_to_user(p->user, parts, 6);
}

// Gọi ở đầu các lệnh đọc/ghi ghế: đơn quá hạn phải được coi là EXPIRED ngay, không chờ luồng nền.
static void sweep_lazy(void) {
    pthread_mutex_lock(&flights_mutex);
    sweep_orders();
    pthread_mutex_unlock(&flights_mutex);
}

// Luồng nền: quét đơn hết hạn rồi gửi các tin PUSH đang chờ.
static void *expiry_thread(void *arg) {
    (void)arg;
    while (1) {
        usleep(100000);
        pending_push_t batch[64];
        int n = 0;
        pthread_mutex_lock(&flights_mutex);
        sweep_orders();
        while (n < 64 && push_queue_length > 0) {
            batch[n++] = push_queue[0];
            memmove(&push_queue[0], &push_queue[1], sizeof(push_queue[0]) * (size_t)(push_queue_length - 1));
            push_queue_length--;
        }
        pthread_mutex_unlock(&flights_mutex);
        for (int i = 0; i < n; i++) push_order_event(&batch[i]);
    }
    return NULL;
}

static void make_booking_code(char *out) {
    static const char alphabet[] = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
    unsigned char bytes[6];
    FILE *f = fopen("/dev/urandom", "rb");
    if (f == NULL || fread(bytes, 1, sizeof(bytes), f) != sizeof(bytes)) {
        for (size_t i = 0; i < sizeof(bytes); i++) bytes[i] = (unsigned char)rand();
    }
    if (f != NULL) fclose(f);
    for (size_t i = 0; i < sizeof(bytes); i++) out[i] = alphabet[bytes[i] % (sizeof(alphabet) - 1)];
    out[6] = '\0';
}

// ---------------------------------------------------------------- vé, thông báo, quản trị chuyến bay (bài proj-notify)
// tickets.txt: <số vé> <tên đăng nhập> <flight id> <trạng thái>
#define MAX_TICKETS 2048
typedef struct {
    char number[16];
    char username[33];
    int flight_id;
    char status[16];
} ticket_t;

static ticket_t tickets[MAX_TICKETS];
static int ticket_count = 0;

static void load_tickets(const char *path) {
    FILE *f = fopen(path, "r");
    if (f == NULL) return;
    char line[256];
    while (fgets(line, sizeof(line), f) != NULL && ticket_count < MAX_TICKETS) {
        if (line[0] == '#' || line[0] == '\n') continue;
        ticket_t *t = &tickets[ticket_count];
        if (sscanf(line, "%15s %32s %d %15s", t->number, t->username, &t->flight_id, t->status) == 4) ticket_count++;
    }
    fclose(f);
}

// ---------------------------------------------------------------- cổng HTTP cho VNPAY (bài proj-http-listener)
#define HTTP_HEADER_LIMIT 8192
static int g_http_port = 0;

// Áp kết quả thanh toán lên đơn. Trả mã RspCode của VNPAY: "00" đã xử lý, "01" không có đơn, "02" đơn không còn chờ thanh toán.
static const char *apply_payment(int order_id, bool success) {
    const char *rsp = "01";
    pending_push_t push;
    bool push_needed = false;
    pthread_mutex_lock(&flights_mutex);
    sweep_orders();
    for (int i = 0; i < order_count; i++) {
        order_t *o = &orders[i];
        if (o->id != order_id) continue;
        if (strcmp(o->status, "HOLD") != 0) {
            rsp = "02";
            break;
        }
        rsp = "00";
        snprintf(o->status, sizeof(o->status), "%s", success ? "PAID" : "FAILED");
        if (!success) release_order_seats(o);
        char text[200];
        snprintf(text, sizeof(text), success ? "Đơn %d đã thanh toán" : "Đơn %d thanh toán thất bại", o->id);
        push.user = o->user;
        push.order_id = o->id;
        push.notification_id = add_notification(o->user, "ORDER", text);
        snprintf(push.status, sizeof(push.status), "%s", o->status);
        snprintf(push.text, sizeof(push.text), "%s", text);
        push_needed = true;
        break;
    }
    pthread_mutex_unlock(&flights_mutex);
    if (push_needed) push_order_event(&push);
    return rsp;
}

static void http_reply(int fd, int code, const char *reason, const char *type, const char *body, const char *extra_headers) {
    char head[512];
    int n = snprintf(head, sizeof(head), "HTTP/1.1 %d %s\r\nContent-Type: %s\r\nContent-Length: %zu\r\n%sConnection: close\r\n\r\n", code, reason, type, strlen(body),
                     extra_headers);
    send_all(fd, head, (size_t)n);
    send_all(fd, body, strlen(body));
}

// Lấy giá trị của tham số `name` trong query (đã giải %XX); trả false nếu không có.
static bool query_value(const char *query, const char *name, char *out, size_t out_size) {
    size_t name_len = strlen(name);
    const char *p = query;
    while (*p != '\0') {
        const char *end = strchr(p, '&');
        size_t part = end == NULL ? strlen(p) : (size_t)(end - p);
        if (part > name_len && strncmp(p, name, name_len) == 0 && p[name_len] == '=') {
            char raw[256];
            size_t len = part - name_len - 1;
            if (len >= sizeof(raw)) len = sizeof(raw) - 1;
            memcpy(raw, p + name_len + 1, len);
            raw[len] = '\0';
            if (decode_field(raw) != S_OK || strlen(raw) >= out_size) return false;
            snprintf(out, out_size, "%s", raw);
            return true;
        }
        if (end == NULL) break;
        p = end + 1;
    }
    return false;
}

static bool is_number_text(const char *s) {
    size_t len = strlen(s);
    if (len == 0 || len > 9) return false;
    for (size_t i = 0; i < len; i++)
        if (!isdigit((unsigned char)s[i])) return false;
    return true;
}

// ---------------------------------------------------------------- ký và kiểm tra URL VNPAY (bài proj-vnpay-sign, proj-ipn)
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

static char g_secret[128] = "";

static int vnpay_urlencode(const char *in, char *out, size_t out_size) {
    size_t length = 0;
    if (out_size == 0) return S_TRUNCATED;
    for (; *in != '\0'; in++) {
        unsigned char c = (unsigned char)*in;
        bool plain = (c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || c == '-' || c == '_' || c == '.';
        size_t need = plain || c == ' ' ? 1 : 3;
        if (length + need >= out_size) return S_TRUNCATED;
        if (plain) out[length++] = (char)c;
        else if (c == ' ') out[length++] = '+';
        else {
            snprintf(out + length, 4, "%%%02X", c);
            length += 3;
        }
    }
    out[length] = '\0';
    return S_OK;
}

static void vnpay_format_stamp(long unix_time, char *out) {
    time_t t = (time_t)(unix_time + 7 * 3600);
    struct tm tm;
    gmtime_r(&t, &tm);
    strftime(out, 16, "%Y%m%d%H%M%S", &tm);
}

static void vnpay_to_hex(const unsigned char *bytes, size_t n, char *out) {
    for (size_t i = 0; i < n; i++) snprintf(out + i * 2, 3, "%02x", bytes[i]);
}

typedef struct {
    const char *key;
    const char *value;
} vnp_param_t;

static int vnp_compare(const void *a, const void *b) {
    return strcmp(((const vnp_param_t *)a)->key, ((const vnp_param_t *)b)->key);
}

static char *vnp_signing_data(vnp_param_t *params, size_t count) {
    qsort(params, count, sizeof(vnp_param_t), vnp_compare);
    size_t capacity = 16;
    for (size_t i = 0; i < count; i++) capacity += strlen(params[i].key) + strlen(params[i].value) * 3 + 4;
    char *data = malloc(capacity);
    if (data == NULL) return NULL;
    size_t used = 0;
    data[0] = '\0';
    for (size_t i = 0; i < count; i++) {
        if (params[i].value[0] == '\0') continue;
        if (used > 0) data[used++] = '&';
        used += (size_t)snprintf(data + used, capacity - used, "%s=", params[i].key);
        char *encoded = data + used;
        vnpay_urlencode(params[i].value, encoded, capacity - used);
        used += strlen(encoded);
    }
    return data;
}

// Dựng URL thanh toán của đơn (bài proj-vnpay-sign). Trả false nếu không vừa bộ đệm.
static bool vnpay_build_url(const char *tmn, const char *return_url, const char *pay_url, long order_id, long amount, const char *info, const char *ip,
                            long created_at, int hold_seconds, char *out, size_t out_size) {
    char amount_text[32], created[16], expires[16], txn_ref[48];
    snprintf(amount_text, sizeof(amount_text), "%ld", amount * 100);
    vnpay_format_stamp(created_at, created);
    vnpay_format_stamp(created_at + hold_seconds, expires);
    snprintf(txn_ref, sizeof(txn_ref), "%ld-%ld", order_id, created_at);
    vnp_param_t params[] = {
        { "vnp_Amount", amount_text }, { "vnp_Command", "pay" }, { "vnp_CreateDate", created }, { "vnp_CurrCode", "VND" },
        { "vnp_ExpireDate", expires }, { "vnp_IpAddr", ip }, { "vnp_Locale", "vn" }, { "vnp_OrderInfo", info },
        { "vnp_OrderType", "other" }, { "vnp_ReturnUrl", return_url }, { "vnp_TmnCode", tmn }, { "vnp_TxnRef", txn_ref },
        { "vnp_Version", "2.1.0" },
    };
    char *data = vnp_signing_data(params, sizeof(params) / sizeof(params[0]));
    if (data == NULL) return false;
    unsigned char mac[64];
    char hex[129];
    hmac_sha512((const unsigned char *)g_secret, strlen(g_secret), (const unsigned char *)data, strlen(data), mac);
    vnpay_to_hex(mac, 64, hex);
    size_t needed = strlen(pay_url) + 1 + strlen(data) + strlen("&vnp_SecureHash=") + 128 + 1;
    bool ok = needed <= out_size;
    if (ok) snprintf(out, out_size, "%s?%s&vnp_SecureHash=%s", pay_url, data, hex);
    free(data);
    return ok;
}

static bool vnp_decode_value(char *s) {
    char *src = s, *dst = s;
    while (*src != '\0') {
        if (*src == '+') {
            *dst++ = ' ';
            src++;
        }
        else if (*src == '%') {
            if (!isxdigit((unsigned char)src[1]) || !isxdigit((unsigned char)src[2])) return false;
            int v = hex_value(src[1]) * 16 + hex_value(src[2]);
            if (v == 0) return false;
            *dst++ = (char)v;
            src += 3;
        }
        else {
            *dst++ = *src++;
        }
    }
    *dst = '\0';
    return true;
}

static bool vnpay_verify(const char *secret, const char *query) {
    if (query[0] == '\0') return false;
    char *copy = strdup(query);
    if (copy == NULL) return false;
    size_t capacity = 8;
    for (const char *p = query; *p != '\0'; p++)
        if (*p == '&') capacity++;
    vnp_param_t *params = malloc(capacity * sizeof(vnp_param_t));
    size_t count = 0;
    bool ok = params != NULL;
    const char *hash = NULL;
    char *cursor = copy;
    while (ok) {
        char *amp = strchr(cursor, '&');
        if (amp != NULL) *amp = '\0';
        char *eq = strchr(cursor, '=');
        if (eq == NULL) {
            ok = false;
            break;
        }
        *eq = '\0';
        if (!vnp_decode_value(eq + 1)) {
            ok = false;
            break;
        }
        for (size_t i = 0; i < count; i++)
            if (strcmp(params[i].key, cursor) == 0) ok = false;
        params[count].key = cursor;
        params[count].value = eq + 1;
        count++;
        if (amp == NULL) break;
        cursor = amp + 1;
    }
    size_t kept = 0;
    for (size_t i = 0; ok && i < count; i++) {
        if (strcmp(params[i].key, "vnp_SecureHash") == 0) hash = params[i].value;
        else if (strcmp(params[i].key, "vnp_SecureHashType") != 0) params[kept++] = params[i];
    }
    bool result = false;
    if (ok && hash != NULL && strlen(hash) == 128) {
        char *data = vnp_signing_data(params, kept);
        if (data != NULL) {
            unsigned char mac[64];
            char hex[129];
            hmac_sha512((const unsigned char *)secret, strlen(secret), (const unsigned char *)data, strlen(data), mac);
            vnpay_to_hex(mac, 64, hex);
            result = strcasecmp(hex, hash) == 0;
            free(data);
        }
    }
    free(params);
    free(copy);
    return result;
}

static bool order_is_pending(const order_t *o) {
    return strcmp(o->status, "HOLD") == 0 || strcmp(o->status, "PENDING_PAYMENT") == 0 || strcmp(o->status, "VERIFYING") == 0;
}

// Xử lý một IPN (đã nhận nguyên query). Trả RspCode theo thứ tự kiểm tra của VNPAY: 97 chữ ký, 01 đơn, 04 số tiền, 02 đã xác nhận, 00 xong.
static const char *process_ipn(const char *query) {
    if (!vnpay_verify(g_secret, query)) return "97";
    char txn[64] = "", amount[40] = "", response_code[16] = "", status_code[16] = "";
    query_value(query, "vnp_TxnRef", txn, sizeof(txn));
    query_value(query, "vnp_Amount", amount, sizeof(amount));
    query_value(query, "vnp_ResponseCode", response_code, sizeof(response_code));
    query_value(query, "vnp_TransactionStatus", status_code, sizeof(status_code));
    char *dash = strchr(txn, '-');
    if (dash == NULL || dash == txn || dash[1] == '\0') return "01";
    *dash = '\0';
    if (!is_number_text(txn)) return "01";
    char *end;
    long created = strtol(dash + 1, &end, 10);
    if (*end != '\0') return "01";
    long order_id = atol(txn);

    const char *rsp = "01";
    pending_push_t pushes[2];
    int push_count = 0;
    int ticket_user = -1, ticket_oid = 0, ticket_count_n = 0, ticket_nid = 0;
    char ticket_booking[7] = "";
    pthread_mutex_lock(&flights_mutex);
    sweep_orders();
    for (int i = 0; i < order_count; i++) {
        order_t *o = &orders[i];
        if (o->id != order_id || o->created != created) continue;
        char want[40];
        snprintf(want, sizeof(want), "%ld", o->total * 100);
        if (strcmp(amount, want) != 0) {
            rsp = "04";
            break;
        }
        bool success = strcmp(response_code, "00") == 0 && strcmp(status_code, "00") == 0;
        if (strcmp(o->status, "PAID") == 0) {
            rsp = "02";
            break;
        }
        char text[200];
        if (order_is_pending(o)) {
            rsp = "00";
            if (success) {
                snprintf(o->status, sizeof(o->status), "PAID");
                o->tickets = o->passengers;
                snprintf(text, sizeof(text), "Đơn %d đã thanh toán", o->id);
                if (o->user >= 0) {
                    char ticket_text[200];
                    snprintf(ticket_text, sizeof(ticket_text), "Đã cấp %d vé cho đơn %d (mã đặt chỗ %s)", o->tickets, o->id, o->booking);
                    ticket_user = o->user;
                    ticket_oid = o->id;
                    ticket_count_n = o->tickets;
                    snprintf(ticket_booking, sizeof(ticket_booking), "%s", o->booking);
                    ticket_nid = 0;   // gán sau khi tạo thông báo ORDER để notification id tăng dần ORDER rồi TICKET
                    (void)ticket_text;
                }
            }
            else {
                snprintf(o->status, sizeof(o->status), "FAILED");
                if (o->flight >= 0) release_order_seats(o);
                snprintf(text, sizeof(text), "Đơn %d thanh toán thất bại", o->id);
            }
            if (o->user >= 0) {
                pending_push_t *p = &pushes[push_count++];
                p->user = o->user;
                p->order_id = o->id;
                p->notification_id = add_notification(o->user, "ORDER", text);
                snprintf(p->status, sizeof(p->status), "%s", o->status);
                snprintf(p->text, sizeof(p->text), "%s", text);
            }
        }
        else if (success && !o->late_recorded) {
            // IPN thành công tới sau khi đơn đã hết hạn/thất bại: tiền đã bị trừ nên ghi nhận và hoàn 100%, không cấp vé
            rsp = "00";
            o->late_recorded = true;
            o->refund = o->total;
            snprintf(text, sizeof(text), "Đơn %d đã %s nhưng đã nhận tiền, sẽ hoàn 100%%", o->id, strcmp(o->status, "EXPIRED") == 0 ? "hết hạn" : "thất bại");
            if (o->user >= 0) {
                pending_push_t *p = &pushes[push_count++];
                p->user = o->user;
                p->order_id = o->id;
                p->notification_id = add_notification(o->user, "ORDER", text);
                snprintf(p->status, sizeof(p->status), "%s", o->status);
                snprintf(p->text, sizeof(p->text), "%s", text);
            }
        }
        else {
            rsp = "02";
        }
        break;
    }
    pthread_mutex_unlock(&flights_mutex);
    for (int i = 0; i < push_count; i++) push_order_event(&pushes[i]);
    if (ticket_user >= 0) {
        char text[200];
        snprintf(text, sizeof(text), "Đã cấp %d vé cho đơn %d (mã đặt chỗ %s)", ticket_count_n, ticket_oid, ticket_booking);
        pthread_mutex_lock(&flights_mutex);
        ticket_nid = add_notification(ticket_user, "TICKET", text);
        pthread_mutex_unlock(&flights_mutex);
        char oid[16], count[16], nid[16];
        snprintf(oid, sizeof(oid), "%d", ticket_oid);
        snprintf(count, sizeof(count), "%d", ticket_count_n);
        snprintf(nid, sizeof(nid), "%d", ticket_nid);
        const char *parts[] = { "PUSH", "TICKET", ticket_booking, oid, count, nid };
        push_to_user(ticket_user, parts, 6);
    }
    return rsp;
}

// Đơn mẫu cho bài proj-ipn: orders.txt = <id> <giờ tạo> <số tiền> <số khách> <trạng thái>
static void load_orders(const char *path) {
    FILE *f = fopen(path, "r");
    if (f == NULL) return;
    char line[256];
    while (fgets(line, sizeof(line), f) != NULL && order_count < MAX_ORDERS) {
        if (line[0] == '#' || line[0] == '\n') continue;
        order_t *o = &orders[order_count];
        memset(o, 0, sizeof(*o));
        o->user = -1;
        o->flight = -1;
        if (sscanf(line, "%d %ld %ld %d %19s", &o->id, &o->created, &o->total, &o->passengers, o->status) == 5) order_count++;
    }
    fclose(f);
}

static void *http_request_thread(void *arg) {
    int fd = (int)(long)arg;
    struct timeval timeout = { 5, 0 };
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout));
    char request[HTTP_HEADER_LIMIT + 1];
    size_t used = 0;
    bool complete = false, too_big = false;
    while (!complete) {
        if (used >= HTTP_HEADER_LIMIT) {
            too_big = true;
            break;
        }
        ssize_t n = recv(fd, request + used, HTTP_HEADER_LIMIT - used, 0);
        if (n <= 0) {
            close(fd);
            return NULL;
        }
        used += (size_t)n;
        request[used] = '\0';
        complete = strstr(request, "\r\n\r\n") != NULL;
    }
    char peer[64] = "unknown";
    struct sockaddr_in addr;
    socklen_t len = sizeof(addr);
    if (getpeername(fd, (struct sockaddr *)&addr, &len) == 0) {
        char ip[INET_ADDRSTRLEN];
        inet_ntop(AF_INET, &addr.sin_addr, ip, sizeof(ip));
        snprintf(peer, sizeof(peer), "%s:%d", ip, ntohs(addr.sin_port));
    }
    char method[16] = "", target[1024] = "", version[16] = "";
    int status = 400;
    if (too_big) {
        status = 431;
        http_reply(fd, 431, "Request Header Fields Too Large", "text/plain", "Header qua lon\n", "");
    }
    else if (sscanf(request, "%15s %1023s %15s", method, target, version) != 3 || strncmp(version, "HTTP/1.", 7) != 0 || target[0] != '/') {
        http_reply(fd, 400, "Bad Request", "text/plain", "Yeu cau sai\n", "");
    }
    else {
        char *query = strchr(target, '?');
        if (query != NULL) *query++ = '\0';
        else query = target + strlen(target);   // query rỗng
        bool is_ipn = strcmp(target, "/vnpay/ipn") == 0, is_return = strcmp(target, "/vnpay/return") == 0;
        bool is_status = false;
        if (!is_ipn && !is_return && !is_status) {
            status = 404;
            http_reply(fd, 404, "Not Found", "text/plain", "Khong co trang nay\n", "");
        }
        else if (strcmp(method, "GET") != 0) {
            status = 405;
            http_reply(fd, 405, "Method Not Allowed", "text/plain", "Chi ho tro GET\n", "Allow: GET\r\n");
        }
        else {
            char ref[64] = "", code[64] = "";
            bool has_ref = query_value(query, "ref", ref, sizeof(ref)) && is_number_text(ref);
            bool has_code = query_value(query, "code", code, sizeof(code)) && code[0] != '\0';
            status = 200;
            if (is_status) {
            }
            else if (is_ipn) {
                const char *rsp = "99";
                rsp = process_ipn(query);
                char body[160];
                snprintf(body, sizeof(body), "{\"RspCode\":\"%s\",\"Message\":\"%s\"}", rsp,
                         strcmp(rsp, "00") == 0 ? "Confirm Success" : strcmp(rsp, "01") == 0 ? "Order not found" : strcmp(rsp, "02") == 0 ? "Order already confirmed"
                         : strcmp(rsp, "04") == 0 ? "Invalid amount" : strcmp(rsp, "97") == 0 ? "Invalid signature" : "Invalid request");
                http_reply(fd, 200, "OK", "application/json", body, "");
            }
            else {
                // Return URL: chỉ hiển thị, tuyệt đối không đổi đơn (business-rules mục 3.4 quy tắc 1)
                char status_text[16] = "KHONG CO";
                if (has_ref) {
                    pthread_mutex_lock(&flights_mutex);
                    sweep_orders();
                    for (int i = 0; i < order_count; i++)
                        if (orders[i].id == atoi(ref)) snprintf(status_text, sizeof(status_text), "%s", orders[i].status);
                    pthread_mutex_unlock(&flights_mutex);
                }
                char body[512];
                snprintf(body, sizeof(body), "<html><body><h1>Ket qua thanh toan</h1><p>Don %s: %s</p><p>Ban co the dong trang nay va quay lai ung dung.</p></body></html>\n",
                         has_ref ? ref : "?", status_text);
                http_reply(fd, 200, "OK", "text/html; charset=utf-8", body, "");
            }
        }
    }
    log_info("HTTP %s %s %s %d", peer, method[0] != '\0' ? method : "-", target[0] != '\0' ? target : "-", status);
    shutdown(fd, SHUT_WR);
    close(fd);
    return NULL;
}

static void *http_accept_thread(void *arg) {
    (void)arg;
    int listener = socket(AF_INET, SOCK_STREAM, 0);
    int enable = 1;
    setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &enable, sizeof(enable));
    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_port = htons((uint16_t)g_http_port);
    addr.sin_addr.s_addr = INADDR_ANY;
    if (bind(listener, (struct sockaddr *)&addr, sizeof(addr)) == -1 || listen(listener, 128) == -1) {
        perror("http bind/listen");
        return NULL;
    }
    while (1) {
        int fd = accept(listener, NULL, NULL);
        if (fd == -1) {
            if (errno != EINTR && errno != ECONNABORTED) usleep(100000);
            continue;
        }
        pthread_t thread;
        if (pthread_create(&thread, NULL, http_request_thread, (void *)(long)fd) != 0) {
            close(fd);
            continue;
        }
        pthread_detach(thread);
    }
    return NULL;
}

// ---------------------------------------------------------------- dispatch
static bool is_valid_request_id(const char *text) {
    size_t length = strlen(text);
    if (length == 0 || length > 10 || text[0] == '0') return false;
    for (size_t i = 0; i < length; i++)
        if (text[i] < '0' || text[i] > '9') return false;
    return atoll(text) <= 2147483647LL;
}

static bool check_state(client_t *client, const request_t *request, session_state_t min_state, session_state_t max_state) {
    if (client->state >= min_state && client->state <= max_state) return true;
    if (client->state == STATE_CONNECTED) send_error(client, request, S_NEED_HELLO, "Cần gửi HELLO trước");
    else if (client->state == STATE_READY) send_error(client, request, S_NOT_AUTHENTICATED, "Lệnh này cần đăng nhập");
    else send_error(client, request, S_ALREADY_AUTHENTICATED, "Lệnh này không dùng được khi đã đăng nhập");
    return false;
}

static bool check_field_count(client_t *client, const request_t *request, size_t field_count, size_t expected) {
    if (field_count == expected) return true;
    send_error(client, request, S_WRONG_FIELD_COUNT, "Sai số trường của lệnh");
    return false;
}

static void handle_hello(client_t *client, const request_t *request, char *fields[], size_t field_count) {
    if (!check_state(client, request, STATE_CONNECTED, STATE_CONNECTED)) return;
    if (!check_field_count(client, request, field_count, 4)) return;
    if (strcmp(fields[2], "1") != 0) {
        send_error(client, request, S_NEED_HELLO, "Phiên bản giao thức không được hỗ trợ");
        return;
    }
    client->state = STATE_READY;
    char now[32], hold[16];
    snprintf(now, sizeof(now), "%ld", (long)time(NULL));
    snprintf(hold, sizeof(hold), "%d", g_hold_seconds);
    const char *extra[] = { SERVER_VERSION, now, hold };
    send_response(client, request, 100, "OK", extra, 3);
}

static void handle_ping(client_t *client, const request_t *request, size_t field_count) {
    if (!check_state(client, request, STATE_READY, STATE_AUTHENTICATED)) return;
    if (!check_field_count(client, request, field_count, 2)) return;
    char now[32];
    snprintf(now, sizeof(now), "%ld", (long)time(NULL));
    const char *extra[] = { now };
    send_response(client, request, 100, "PONG", extra, 1);
}

static void handle_quit(client_t *client, const request_t *request, size_t field_count) {
    if (!check_field_count(client, request, field_count, 2)) return;
    send_response(client, request, 100, "BYE", NULL, 0);
    client->should_close = true;
}

static void send_login_ok(client_t *client, const request_t *request, int index) {
    char uid[16];
    snprintf(uid, sizeof(uid), "%d", index + 1);
    const char *extra[] = { uid, accounts[index].username, accounts[index].is_admin ? "1" : "0", accounts[index].token };
    send_response(client, request, 100, "OK", extra, 4);
}

// REGISTER|<id>|<username>|<email>|<password>|[phone]
static void handle_register(client_t *client, const request_t *request, char *fields[], size_t field_count) {
    if (!check_state(client, request, STATE_READY, STATE_READY)) return;
    if (!check_field_count(client, request, field_count, 6)) return;
    const char *username = fields[2], *email = fields[3], *password = fields[4], *phone = fields[5];
    if (!is_valid_username(username) || !is_valid_email(email) || !is_valid_phone(phone)) {
        send_error(client, request, 200, "Giá trị sai định dạng");
        return;
    }
    size_t password_len = strlen(password);
    if (password_len > 128 || !is_printable_password(password)) {
        send_error(client, request, 200, "Giá trị sai định dạng");
        return;
    }
    if (password_len < 8) {
        send_error(client, request, 204, "Mật khẩu phải có ít nhất 8 ký tự");
        return;
    }
    char email_lower[255];
    for (size_t i = 0; i <= strlen(email); i++) email_lower[i] = (char)tolower((unsigned char)email[i]);

    pthread_mutex_lock(&auth_mutex);
    int code = 0, index = -1;
    for (int i = 0; i < account_count; i++) {
        if (strcmp(accounts[i].username, username) == 0) {
            code = 201;
            break;
        }
    }
    for (int i = 0; code == 0 && i < account_count; i++) {
        if (strcmp(accounts[i].email, email_lower) == 0) code = 202;
    }
    if (code == 0 && account_count >= MAX_ACCOUNTS) code = 900;
    if (code == 0) {
        index = account_count++;
        snprintf(accounts[index].username, sizeof(accounts[index].username), "%s", username);
        snprintf(accounts[index].email, sizeof(accounts[index].email), "%s", email_lower);
        snprintf(accounts[index].phone, sizeof(accounts[index].phone), "%s", phone);
        snprintf(accounts[index].password, sizeof(accounts[index].password), "%s", password);
        accounts[index].is_admin = false;
        accounts[index].token_valid = false;
        accounts[index].owner = NULL;
    }
    pthread_mutex_unlock(&auth_mutex);
    if (code != 0) {
        send_error(client, request, code, code == 201 ? "Tên đăng nhập đã có" : code == 202 ? "Email đã có" : "Lỗi hệ thống");
        return;
    }
    char uid[16];
    snprintf(uid, sizeof(uid), "%d", index + 1);
    const char *extra[] = { uid };
    send_response(client, request, 100, "OK", extra, 1);
}

// LOGIN|<id>|<username>|<password>
static void handle_login(client_t *client, const request_t *request, char *fields[], size_t field_count) {
    if (!check_state(client, request, STATE_READY, STATE_READY)) return;
    if (!check_field_count(client, request, field_count, 4)) return;
    const char *username = fields[2], *password = fields[3];
    int found = -1;
    if (is_valid_username(username) && strlen(password) <= 128) {
        pthread_mutex_lock(&auth_mutex);
        for (int i = 0; i < account_count; i++) {
            if (strcmp(accounts[i].username, username) == 0 && strcmp(accounts[i].password, password) == 0) {
                found = i;
                open_session(i, client);
                break;
            }
        }
        pthread_mutex_unlock(&auth_mutex);
    }
    if (found < 0) {
        send_error(client, request, 203, "Sai tên đăng nhập hoặc mật khẩu");
        return;
    }
    client->state = STATE_AUTHENTICATED;
    send_login_ok(client, request, found);
}

// RESUME|<id>|<token>
static void handle_resume(client_t *client, const request_t *request, char *fields[], size_t field_count) {
    if (!check_state(client, request, STATE_READY, STATE_READY)) return;
    if (!check_field_count(client, request, field_count, 3)) return;
    int found = -1;
    pthread_mutex_lock(&auth_mutex);
    for (int i = 0; i < account_count; i++) {
        if (accounts[i].token_valid && strcmp(accounts[i].token, fields[2]) == 0) {
            found = i;
            open_session(i, client);
            break;
        }
    }
    pthread_mutex_unlock(&auth_mutex);
    if (found < 0) {
        send_error(client, request, 205, "Token sai hoặc hết hạn");
        return;
    }
    client->state = STATE_AUTHENTICATED;
    send_login_ok(client, request, found);
}

// LOGOUT|<id>
static void handle_logout(client_t *client, const request_t *request, size_t field_count) {
    if (!check_state(client, request, STATE_AUTHENTICATED, STATE_AUTHENTICATED)) return;
    if (!check_field_count(client, request, field_count, 2)) return;
    pthread_mutex_lock(&auth_mutex);
    if (client->user >= 0) {
        accounts[client->user].token_valid = false;
        if (accounts[client->user].owner == client) accounts[client->user].owner = NULL;
    }
    client->user = -1;
    pthread_mutex_unlock(&auth_mutex);
    client->state = STATE_READY;
    send_response(client, request, 100, "OK", NULL, 0);
}

static void add_flight_row(char *rows, size_t *used, const char *id, const char *direction, const flight_t *fl, bool business, size_t *n) {
    char fid[16], depart[24], arrive[24], minutes[16], price[24], free_text[16];
    snprintf(fid, sizeof(fid), "%d", fl->id);
    snprintf(depart, sizeof(depart), "%ld", fl->depart);
    snprintf(arrive, sizeof(arrive), "%ld", fl->depart + fl->minutes * 60L);
    snprintf(minutes, sizeof(minutes), "%d", fl->minutes);
    snprintf(price, sizeof(price), "%d", business ? fl->bus_price : fl->econ_price);
    snprintf(free_text, sizeof(free_text), "%d", free_seats(fl, business));
    const char *parts[] = { "ROW", id, direction, fid, fl->airline, airline_name(fl->airline), fl->number, fl->from, fl->to,
                            depart, arrive, minutes, business ? "BUSINESS" : "ECONOMY", price, free_text, fl->status };
    if (*n < MAX_ROWS && append_row(rows, 4096 * 64, used, parts, sizeof(parts) / sizeof(parts[0]))) (*n)++;
}

static void collect_flights(const char *from, const char *to, long day, int passengers, bool business, const char *airline, int mode,
                            const flight_t **out, int *count) {
    *count = 0;
    for (int i = 0; i < flight_count; i++) {
        if (!eligible(&flights[i], from, to, day, passengers, business, airline)) continue;
        int j = (*count)++;
        while (j > 0 && compare_flights(&flights[i], out[j - 1], mode, business) < 0) {
            out[j] = out[j - 1];
            j--;
        }
        out[j] = &flights[i];
    }
}

// SEARCH|<id>|<from>|<to>|<ngày đi>|[ngày về]|<số khách>|<hạng>|[sắp xếp]|[hãng]
static void handle_search(client_t *client, const request_t *request, char *fields[], size_t field_count) {
    if (!check_state(client, request, STATE_READY, STATE_AUTHENTICATED)) return;
    sweep_lazy();
    if (!check_field_count(client, request, field_count, 10)) return;
    const char *from = fields[2], *to = fields[3];
    long day_out, day_ret = -1;
    int passengers, mode = 0;
    bool business, has_return = fields[5][0] != '\0';
    const char *sort = fields[8], *airline = fields[9];
    bool ok = is_airport(from) && is_airport(to) && strcmp(from, to) != 0 && parse_date(fields[4], &day_out) && day_out >= today_vn()
              && (!has_return || (parse_date(fields[5], &day_ret) && day_ret >= day_out)) && is_passenger_count(fields[6], &passengers)
              && is_class(fields[7], &business)
              && (sort[0] == '\0' || strcmp(sort, "PRICE") == 0 || strcmp(sort, "DURATION") == 0 || strcmp(sort, "DEPART") == 0)
              && (airline[0] == '\0' || (strlen(airline) == 2 && isupper((unsigned char)airline[0]) && isupper((unsigned char)airline[1])));
    if (!ok) {
        send_error(client, request, 200, "Giá trị sai định dạng hoặc ngoài phạm vi");
        return;
    }
    if (strcmp(sort, "DURATION") == 0) mode = 1;
    else if (strcmp(sort, "DEPART") == 0) mode = 2;

    char *rows = malloc(4096 * 64);
    if (rows == NULL) return;
    size_t used = 0, n = 0;
    const flight_t *picked[MAX_FLIGHTS];
    int count;
    pthread_mutex_lock(&flights_mutex);
    collect_flights(from, to, day_out, passengers, business, airline, mode, picked, &count);
    for (int i = 0; i < count; i++) add_flight_row(rows, &used, request->id, "OUT", picked[i], business, &n);
    if (has_return) {
        collect_flights(to, from, day_ret, passengers, business, airline, mode, picked, &count);
        for (int i = 0; i < count; i++) add_flight_row(rows, &used, request->id, "RET", picked[i], business, &n);
    }
    pthread_mutex_unlock(&flights_mutex);
    send_list(client, request, "OK", NULL, 0, rows, used, n);
    free(rows);
}

// COMPARE|<id>|<from>|<to>|<ngày đi>|<số khách>|<hạng>
static void handle_compare(client_t *client, const request_t *request, char *fields[], size_t field_count) {
    if (!check_state(client, request, STATE_READY, STATE_AUTHENTICATED)) return;
    sweep_lazy();
    if (!check_field_count(client, request, field_count, 7)) return;
    long day;
    int passengers;
    bool business;
    if (!(is_airport(fields[2]) && is_airport(fields[3]) && strcmp(fields[2], fields[3]) != 0 && parse_date(fields[4], &day) && day >= today_vn()
          && is_passenger_count(fields[5], &passengers) && is_class(fields[6], &business))) {
        send_error(client, request, 200, "Giá trị sai định dạng hoặc ngoài phạm vi");
        return;
    }
    char *rows = malloc(4096 * 64);
    if (rows == NULL) return;
    size_t used = 0, n = 0;
    const flight_t *picked[MAX_FLIGHTS];
    int count;
    pthread_mutex_lock(&flights_mutex);
    collect_flights(fields[2], fields[3], day, passengers, business, "", 0, picked, &count);
    const char *codes[MAX_FLIGHTS];
    int code_count = 0;
    for (int i = 0; i < count; i++) {
        int j = 0;
        while (j < code_count && strcmp(codes[j], picked[i]->airline) != 0) j++;
        if (j == code_count) codes[code_count++] = picked[i]->airline;
    }
    for (int a = 1; a < code_count; a++) {   // sắp mã hãng tăng dần
        const char *key = codes[a];
        int b = a;
        while (b > 0 && strcmp(codes[b - 1], key) > 0) {
            codes[b] = codes[b - 1];
            b--;
        }
        codes[b] = key;
    }
    for (int a = 0; a < code_count; a++) {
        long total = 0, lowest = 0, earliest = 0;
        int flights_n = 0, shortest = 0;
        for (int i = 0; i < count; i++) {
            if (strcmp(picked[i]->airline, codes[a]) != 0) continue;
            long price = business ? picked[i]->bus_price : picked[i]->econ_price;
            if (flights_n == 0 || price < lowest) lowest = price;
            if (flights_n == 0 || picked[i]->minutes < shortest) shortest = picked[i]->minutes;
            if (flights_n == 0 || picked[i]->depart < earliest) earliest = picked[i]->depart;
            total += price;
            flights_n++;
        }
        char count_text[16], low[24], avg[24], shortest_text[16], first[24];
        snprintf(count_text, sizeof(count_text), "%d", flights_n);
        snprintf(low, sizeof(low), "%ld", lowest);
        snprintf(avg, sizeof(avg), "%ld", total / flights_n);
        snprintf(shortest_text, sizeof(shortest_text), "%d", shortest);
        snprintf(first, sizeof(first), "%ld", earliest);
        const char *parts[] = { "ROW", request->id, codes[a], airline_name(codes[a]), count_text, low, avg, shortest_text, first };
        if (n < MAX_ROWS && append_row(rows, 4096 * 64, &used, parts, sizeof(parts) / sizeof(parts[0]))) n++;
    }
    pthread_mutex_unlock(&flights_mutex);
    send_list(client, request, "OK", NULL, 0, rows, used, n);
    free(rows);
}

// SEATMAP|<id>|<flight id>|<hạng>
static void handle_seatmap(client_t *client, const request_t *request, char *fields[], size_t field_count) {
    if (!check_state(client, request, STATE_READY, STATE_AUTHENTICATED)) return;
    sweep_lazy();
    if (!check_field_count(client, request, field_count, 4)) return;
    bool business;
    const char *fid = fields[2];
    bool digits = fid[0] != '\0' && strlen(fid) <= 9;
    for (size_t i = 0; digits && fid[i] != '\0'; i++)
        if (!isdigit((unsigned char)fid[i])) digits = false;
    if (!digits || !is_class(fields[3], &business)) {
        send_error(client, request, 200, "Giá trị sai định dạng");
        return;
    }
    int id = atoi(fid);
    char *rows = malloc(4096 * 64);
    if (rows == NULL) return;
    size_t used = 0, n = 0;
    bool found = false;
    pthread_mutex_lock(&flights_mutex);
    for (int i = 0; i < flight_count; i++) {
        if (flights[i].id != id) continue;
        found = true;
        int total = business ? flights[i].bus_total : flights[i].econ_total;
        for (int k = 1; k <= total; k++) {
            char seat[8];
            seat_name(business, k, seat);
            const char *parts[] = { "ROW", request->id, seat, seat_unavailable(&flights[i], business, k, seat) ? "TAKEN" : "FREE" };
            if (n < MAX_ROWS && append_row(rows, 4096 * 64, &used, parts, 4)) n++;
        }
        break;
    }
    pthread_mutex_unlock(&flights_mutex);
    if (!found) send_error(client, request, 210, "Không có chuyến bay");
    else send_list(client, request, "OK", NULL, 0, rows, used, n);
    free(rows);
}

static bool is_seat_format(const char *s) {
    size_t len = strlen(s);
    if (len < 2 || len > 3 || !isupper((unsigned char)s[len - 1])) return false;
    for (size_t i = 0; i + 1 < len; i++)
        if (!isdigit((unsigned char)s[i])) return false;
    return true;
}

static bool is_document(const char *s) {
    size_t len = strlen(s);
    if (len == 0) return true;
    if (len < 9 || len > 20) return false;
    for (size_t i = 0; i < len; i++)
        if (!isalnum((unsigned char)s[i])) return false;
    return true;
}

static bool is_flight_id(const char *s) {
    size_t len = strlen(s);
    if (len == 0 || len > 9) return false;
    for (size_t i = 0; i < len; i++)
        if (!isdigit((unsigned char)s[i])) return false;
    return true;
}

// BOOK|<id>|<hạng>|<email>|<flight đi>|<flight về>|<n>| + n nhóm 5 trường: tên, ngày sinh, số giấy tờ, ghế đi, ghế về
static void handle_book(client_t *client, const request_t *request, char *fields[], size_t field_count) {
    if (!check_state(client, request, STATE_AUTHENTICATED, STATE_AUTHENTICATED)) return;
    if (field_count < 7) {
        send_error(client, request, S_WRONG_FIELD_COUNT, "Sai số trường của lệnh");
        return;
    }
    int n;
    if (!is_passenger_count(fields[6], &n)) {
        send_error(client, request, 200, "Số khách phải từ 1 đến 9");
        return;
    }
    if (field_count != 7 + 5 * (size_t)n) {
        send_error(client, request, S_WRONG_FIELD_COUNT, "Sai số trường của lệnh");
        return;
    }
    bool business;
    if (!is_class(fields[2], &business) || !is_valid_email(fields[3]) || !is_flight_id(fields[4]) || fields[5][0] != '\0') {
        send_error(client, request, 200, "Giá trị sai định dạng");
        return;
    }
    const char *chosen[9];
    for (int k = 0; k < n; k++) {
        char **g = &fields[7 + 5 * k];   // tên, ngày sinh, số giấy tờ, ghế đi, ghế về
        long day;
        if (g[0][0] == '\0' || strlen(g[0]) > 150 || (g[1][0] != '\0' && !parse_date(g[1], &day)) || !is_document(g[2])
            || (g[3][0] != '\0' && !is_seat_format(g[3])) || g[4][0] != '\0') {
            send_error(client, request, 200, "Giá trị sai định dạng");
            return;
        }
        chosen[k] = g[3];
        for (int j = 0; j < k; j++) {
            if (chosen[k][0] != '\0' && strcmp(chosen[j], chosen[k]) == 0) {
                send_error(client, request, 200, "Hai hành khách chọn cùng một ghế");
                return;
            }
        }
    }
    sweep_lazy();
    int fid = atoi(fields[4]);
    int user = client->user;

    pthread_mutex_lock(&flights_mutex);
    int fi = -1;
    for (int i = 0; i < flight_count; i++)
        if (flights[i].id == fid) fi = i;
    int code = 0;
    flight_t *fl = fi >= 0 ? &flights[fi] : NULL;
    int seat_k[9];
    if (fl == NULL) code = 210;
    else if ((strcmp(fl->status, "SCHEDULED") != 0 && strcmp(fl->status, "DELAYED") != 0) || fl->depart < flight_now() + 3 * 3600) code = 211;
    int pending = 0;
    for (int i = 0; code == 0 && i < order_count; i++)
        if (orders[i].user == user && strcmp(orders[i].status, "HOLD") == 0) pending++;
    if (code == 0 && pending >= 2) code = 222;
    int total_seats = fl != NULL ? (business ? fl->bus_total : fl->econ_total) : 0;
    bool used[513];
    memset(used, 0, sizeof(used));
    for (int k = 0; code == 0 && k < n; k++) {
        seat_k[k] = 0;
        if (chosen[k][0] == '\0') continue;
        for (int j = 1; j <= total_seats && seat_k[k] == 0; j++) {
            char name[8];
            seat_name(business, j, name);
            if (strcmp(name, chosen[k]) == 0) seat_k[k] = j;
        }
        char name[8];
        if (seat_k[k] == 0) code = 220;
        else {
            seat_name(business, seat_k[k], name);
            if (seat_unavailable(fl, business, seat_k[k], name)) code = 220;
            else used[seat_k[k]] = true;
        }
    }
    for (int k = 0; code == 0 && k < n; k++) {
        if (seat_k[k] != 0) continue;
        for (int j = 1; j <= total_seats; j++) {
            char name[8];
            seat_name(business, j, name);
            if (!used[j] && !seat_unavailable(fl, business, j, name)) {
                seat_k[k] = j;
                used[j] = true;
                break;
            }
        }
        if (seat_k[k] == 0) code = 221;
    }
    if (code == 0 && order_count >= MAX_ORDERS) code = 900;
    char *rows = NULL;
    size_t used_len = 0, rows_n = 0;
    char order_id[16], total_text[24], expires_text[24];
    char booking[7];
    if (code == 0) {
        order_t *o = &orders[order_count++];
        memset(o, 0, sizeof(*o));
        o->id = order_count;
        o->user = user;
        o->flight = fi;
        o->business = business;
        o->passengers = n;
        long price = business ? fl->bus_price : fl->econ_price;
        o->total = price * n;
        o->created = (long)time(NULL);
        o->expires = o->created + g_hold_seconds;
        snprintf(o->status, sizeof(o->status), "HOLD");
        for (int attempt = 0; attempt < 100; attempt++) {
            make_booking_code(o->booking);
            bool clash = false;
            for (int i = 0; i + 1 < order_count; i++)
                if (strcmp(orders[i].booking, o->booking) == 0) clash = true;
            if (!clash) break;
        }
        snprintf(booking, sizeof(booking), "%s", o->booking);
        rows = malloc(4096 * 64);
        for (int k = 0; k < n; k++) {
            o->seats[k] = seat_k[k];
            if (business) fl->held_bus[seat_k[k]] = true;
            else fl->held_econ[seat_k[k]] = true;
            char index[8], fid_text[16], seat[8], price_text[24];
            snprintf(index, sizeof(index), "%d", k + 1);
            snprintf(fid_text, sizeof(fid_text), "%d", fl->id);
            seat_name(business, seat_k[k], seat);
            snprintf(price_text, sizeof(price_text), "%ld", price);
            const char *parts[] = { "ROW", request->id, index, "OUT", fid_text, seat, price_text };
            if (rows != NULL && append_row(rows, 4096 * 64, &used_len, parts, 7)) rows_n++;
        }
        snprintf(order_id, sizeof(order_id), "%d", o->id);
        snprintf(total_text, sizeof(total_text), "%ld", o->total);
        snprintf(expires_text, sizeof(expires_text), "%ld", o->expires);
    }
    pthread_mutex_unlock(&flights_mutex);

    if (code != 0) {
        send_error(client, request, code, code == 210 ? "Không có chuyến bay" : code == 211 ? "Chuyến bay không đặt được" : code == 222 ? "Đã có 2 đơn chờ thanh toán"
                   : code == 220 ? "Ghế không còn trống" : code == 221 ? "Không đủ ghế trống" : "Lỗi hệ thống");
        return;
    }
    if (rows == NULL) return;
    const char *head[] = { booking, order_id, total_text, expires_text };
    send_list(client, request, "OK", head, 4, rows, used_len, rows_n);
    free(rows);
}

// ORDER|<id>|<order id>
static void handle_order(client_t *client, const request_t *request, char *fields[], size_t field_count) {
    if (!check_state(client, request, STATE_AUTHENTICATED, STATE_AUTHENTICATED)) return;
    if (!check_field_count(client, request, field_count, 3)) return;
    if (!is_flight_id(fields[2])) {
        send_error(client, request, 200, "Mã đơn sai định dạng");
        return;
    }
    sweep_lazy();
    int oid = atoi(fields[2]);
    char order_id[16], amount[24], expires[24], status[20], booking[7];
    bool found = false;
    pthread_mutex_lock(&flights_mutex);
    for (int i = 0; i < order_count; i++) {
        if (orders[i].id != oid || orders[i].user != client->user) continue;
        found = true;
        snprintf(order_id, sizeof(order_id), "%d", orders[i].id);
        snprintf(amount, sizeof(amount), "%ld", orders[i].total);
        snprintf(expires, sizeof(expires), "%ld", orders[i].expires);
        snprintf(status, sizeof(status), "%s", orders[i].status);
        snprintf(booking, sizeof(booking), "%s", orders[i].booking);
    }
    pthread_mutex_unlock(&flights_mutex);
    if (!found) {
        send_error(client, request, 223, "Không có đơn");
        return;
    }
    const char *extra[] = { order_id, "BOOKING", status, amount, expires, booking };
    send_response(client, request, 100, "OK", extra, 6);
}

// NOTIFICATIONS|<id>|<chỉ chưa đọc 0/1>
static void handle_notifications(client_t *client, const request_t *request, char *fields[], size_t field_count) {
    if (!check_state(client, request, STATE_AUTHENTICATED, STATE_AUTHENTICATED)) return;
    if (!check_field_count(client, request, field_count, 3)) return;
    if (strcmp(fields[2], "0") != 0 && strcmp(fields[2], "1") != 0) {
        send_error(client, request, 200, "Giá trị sai định dạng");
        return;
    }
    bool unread_only = fields[2][0] == '1';
    char *rows = malloc(4096 * 64);
    if (rows == NULL) return;
    size_t used = 0, n = 0;
    pthread_mutex_lock(&flights_mutex);
    for (int i = 0; i < notification_count; i++) {
        notification_t *nt = &notifications[i];
        if (nt->user != client->user || (unread_only && nt->read)) continue;
        char nid[16], when[24];
        snprintf(nid, sizeof(nid), "%d", nt->id);
        snprintf(when, sizeof(when), "%ld", nt->time);
        const char *parts[] = { "ROW", request->id, nid, nt->type, when, nt->read ? "1" : "0", nt->text };
        if (n < MAX_ROWS && append_row(rows, 4096 * 64, &used, parts, 7)) n++;
    }
    pthread_mutex_unlock(&flights_mutex);
    send_list(client, request, "OK", NULL, 0, rows, used, n);
    free(rows);
}

// NOTIFY_READ|<id>|<notification id>
static void handle_notify_read(client_t *client, const request_t *request, char *fields[], size_t field_count) {
    if (!check_state(client, request, STATE_AUTHENTICATED, STATE_AUTHENTICATED)) return;
    if (!check_field_count(client, request, field_count, 3)) return;
    bool ok = is_flight_id(fields[2]);
    if (ok) {
        int nid = atoi(fields[2]);
        ok = false;
        pthread_mutex_lock(&flights_mutex);
        for (int i = 0; i < notification_count; i++) {
            if (notifications[i].id == nid && notifications[i].user == client->user) {
                notifications[i].read = true;
                ok = true;
            }
        }
        pthread_mutex_unlock(&flights_mutex);
    }
    if (!ok) {
        send_error(client, request, 200, "Không có thông báo này");
        return;
    }
    send_response(client, request, 100, "OK", NULL, 0);
}

static int find_account(const char *username) {
    int found = -1;
    pthread_mutex_lock(&auth_mutex);
    for (int i = 0; i < account_count; i++)
        if (strcmp(accounts[i].username, username) == 0) found = i;
    pthread_mutex_unlock(&auth_mutex);
    return found;
}

// ADMIN_FLIGHT|<id>|<flight id>|<DELAY/RESCHEDULE/CANCEL>|[giờ đi mới]|<lý do>
static void handle_admin_flight(client_t *client, const request_t *request, char *fields[], size_t field_count) {
    if (!check_field_count(client, request, field_count, 6)) return;
    const char *type = fields[3], *new_text = fields[4], *reason = fields[5];
    bool is_cancel = strcmp(type, "CANCEL") == 0;
    bool ok = is_flight_id(fields[2]) && (strcmp(type, "DELAY") == 0 || strcmp(type, "RESCHEDULE") == 0 || is_cancel) && reason[0] != '\0' && strlen(reason) <= 500;
    long new_depart = 0;
    if (ok && is_cancel) ok = new_text[0] == '\0';
    if (ok && !is_cancel) {
        size_t len = strlen(new_text);
        ok = len > 0 && len <= 11;
        for (size_t i = 0; ok && i < len; i++)
            if (!isdigit((unsigned char)new_text[i])) ok = false;
        if (ok) new_depart = atol(new_text);
        ok = ok && new_depart > 0;
    }
    if (!ok) {
        send_error(client, request, 200, "Giá trị sai định dạng");
        return;
    }
    int fid = atoi(fields[2]);
    int code = 0, affected = 0, recipients = 0;
    struct { int user; int nid; } sent[MAX_TICKETS];
    char number[9] = "", old_text[24] = "", new_out[24] = "", fid_text[16];
    pthread_mutex_lock(&flights_mutex);
    flight_t *fl = NULL;
    for (int i = 0; i < flight_count; i++)
        if (flights[i].id == fid) fl = &flights[i];
    if (fl == NULL) code = 210;
    else if (strcmp(fl->status, "CANCELLED") == 0) code = 211;
    else if (strcmp(type, "DELAY") == 0 && new_depart <= fl->depart) code = 200;
    else if (strcmp(type, "RESCHEDULE") == 0 && new_depart == fl->depart) code = 200;
    if (code == 0) {
        snprintf(number, sizeof(number), "%s", fl->number);
        snprintf(old_text, sizeof(old_text), "%ld", fl->depart);
        snprintf(fid_text, sizeof(fid_text), "%d", fl->id);
        if (is_cancel) snprintf(fl->status, sizeof(fl->status), "CANCELLED");
        else {
            snprintf(fl->status, sizeof(fl->status), "%s", strcmp(type, "DELAY") == 0 ? "DELAYED" : "RESCHEDULED");
            fl->depart = new_depart;
            snprintf(new_out, sizeof(new_out), "%ld", new_depart);
        }
        for (int i = 0; i < ticket_count; i++) {
            if (tickets[i].flight_id != fid || strcmp(tickets[i].status, "ISSUED") != 0) continue;
            affected++;
            int user = find_account(tickets[i].username);
            bool seen = false;
            for (int j = 0; j < recipients; j++)
                if (sent[j].user == user) seen = true;
            if (user < 0 || seen) continue;
            char text[300];
            snprintf(text, sizeof(text), "Chuyến %s %s: %s", number, type, reason);
            sent[recipients].user = user;
            sent[recipients].nid = add_notification(user, "FLIGHT", text);
            recipients++;
        }
    }
    pthread_mutex_unlock(&flights_mutex);
    if (code != 0) {
        send_error(client, request, code, code == 210 ? "Không có chuyến bay" : code == 211 ? "Chuyến đã hủy" : "Giá trị sai định dạng");
        return;
    }
    for (int j = 0; j < recipients; j++) {
        char nid[16];
        snprintf(nid, sizeof(nid), "%d", sent[j].nid);
        const char *parts[] = { "PUSH", "FLIGHT", fid_text, number, type, old_text, new_out, nid, reason };
        push_to_user(sent[j].user, parts, 9);
    }
    char count[16];
    snprintf(count, sizeof(count), "%d", affected);
    const char *extra[] = { count };
    send_response(client, request, 100, "OK", extra, 1);
}

// PAY|<id>|<order id>: tạo link thanh toán VNPAY (đã ký). HOLD -> PENDING_PAYMENT; gọi lại trả đúng link cũ.
static void handle_pay(client_t *client, const request_t *request, char *fields[], size_t field_count) {
    if (!check_state(client, request, STATE_AUTHENTICATED, STATE_AUTHENTICATED)) return;
    if (!check_field_count(client, request, field_count, 3)) return;
    if (!is_flight_id(fields[2])) {
        send_error(client, request, 200, "Mã đơn sai định dạng");
        return;
    }
    sweep_lazy();
    int oid = atoi(fields[2]);
    int code = 223;
    char link[2048] = "", expires[24] = "";
    pthread_mutex_lock(&flights_mutex);
    for (int i = 0; i < order_count; i++) {
        order_t *o = &orders[i];
        if (o->id != oid || o->user != client->user) continue;
        if (strcmp(o->status, "EXPIRED") == 0) code = 224;
        else if (strcmp(o->status, "HOLD") != 0 && strcmp(o->status, "PENDING_PAYMENT") != 0) code = 225;
        else {
            char info[48], ret[96];
            snprintf(info, sizeof(info), "Thanh toan don %d", o->id);
            snprintf(ret, sizeof(ret), "http://localhost:%d/vnpay/return", g_http_port);
            if (vnpay_build_url("ABC12345", ret, "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html", o->id, o->total, info, "127.0.0.1", o->created,
                                g_hold_seconds, link, sizeof(link))) {
                snprintf(o->status, sizeof(o->status), "PENDING_PAYMENT");
                snprintf(expires, sizeof(expires), "%ld", o->expires);
                code = 100;
            }
            else code = 900;
        }
        break;
    }
    pthread_mutex_unlock(&flights_mutex);
    if (code != 100) {
        send_error(client, request, code, code == 223 ? "Không có đơn" : code == 224 ? "Đơn đã hết hạn" : code == 225 ? "Trạng thái đơn không hợp lệ" : "Lỗi hệ thống");
        return;
    }
    const char *extra[] = { link, expires };
    send_response(client, request, 100, "OK", extra, 2);
}

static void dispatch_command(client_t *client, char *fields[], size_t field_count) {
    const char *command = fields[0];
    if (field_count < 2 || command[0] == '\0' || strlen(command) >= COMMAND_NAME_SIZE || !is_valid_request_id(fields[1])) {
        request_t unreadable = { "0", command };
        send_error(client, &unreadable, S_BAD_SYNTAX, "Sai cú pháp");
        return;
    }
    request_t request = { fields[1], command };
    if (strcmp(command, "HELLO") == 0) handle_hello(client, &request, fields, field_count);
    else if (strcmp(command, "PING") == 0) handle_ping(client, &request, field_count);
    else if (strcmp(command, "QUIT") == 0) handle_quit(client, &request, field_count);
    else if (strcmp(command, "REGISTER") == 0) handle_register(client, &request, fields, field_count);
    else if (strcmp(command, "LOGIN") == 0) handle_login(client, &request, fields, field_count);
    else if (strcmp(command, "RESUME") == 0) handle_resume(client, &request, fields, field_count);
    else if (strcmp(command, "LOGOUT") == 0) handle_logout(client, &request, field_count);
    else if (strcmp(command, "SEARCH") == 0) handle_search(client, &request, fields, field_count);
    else if (strcmp(command, "COMPARE") == 0) handle_compare(client, &request, fields, field_count);
    else if (strcmp(command, "SEATMAP") == 0) handle_seatmap(client, &request, fields, field_count);
    else if (strcmp(command, "BOOK") == 0) handle_book(client, &request, fields, field_count);
    else if (strcmp(command, "ORDER") == 0) handle_order(client, &request, fields, field_count);
    else if (strcmp(command, "PAY") == 0) handle_pay(client, &request, fields, field_count);
    else if (strcmp(command, "NOTIFICATIONS") == 0) handle_notifications(client, &request, fields, field_count);
    else if (strcmp(command, "NOTIFY_READ") == 0) handle_notify_read(client, &request, fields, field_count);
    else if (strncmp(command, "ADMIN_", 6) == 0) {
        // Lệnh ADMIN_*: trạng thái (304/305) rồi quyền quản trị (306) rồi mới tới tên lệnh và số trường
        if (check_state(client, &request, STATE_AUTHENTICATED, STATE_AUTHENTICATED)) {
            if (client->user < 0 || !accounts[client->user].is_admin) send_error(client, &request, S_FORBIDDEN, "Cần quyền quản trị");
            else if (strcmp(command, "ADMIN_FLIGHT") == 0) handle_admin_flight(client, &request, fields, field_count);
            else send_error(client, &request, S_UNKNOWN_COMMAND, "Lệnh không tồn tại");
        }
    }
    else send_error(client, &request, S_UNKNOWN_COMMAND, "Lệnh không tồn tại");
}

static void process_line(client_t *client, char *line) {
    char *fields[MAX_FIELD_COUNT];
    size_t field_count;
    char command[COMMAND_NAME_SIZE];
    log_extract_command(line, command, sizeof(command));
    log_message(client->fd, client->peer, false, command, line);
    request_t unreadable = { "0", command };
    status_t status = codec_split(line, fields, MAX_FIELD_COUNT, &field_count);
    if (status == S_WRONG_FIELD_COUNT) {
        send_error(client, &unreadable, S_WRONG_FIELD_COUNT, "Quá nhiều trường");
        return;
    }
    if (status != S_OK) {
        send_error(client, &unreadable, S_BAD_SYNTAX, "Sai cú pháp");
        return;
    }
    dispatch_command(client, fields, field_count);
}

static void handle_client(client_t *client) {
    framer_t framer;
    framer_init(&framer, true);
    char buffer[RECV_BUFFER_SIZE];
    char line[MAX_LINE_SIZE];
    log_info("fd=%d %s CONNECT", client->fd, client->peer);
    while (!client->should_close) {
        ssize_t received = recv(client->fd, buffer, framer_free_size(&framer), 0);
        if (received <= 0) break;
        if (framer_feed(&framer, buffer, (size_t)received) != S_OK) break;
        while (!client->should_close) {
            size_t length;
            framer_result_t result = framer_next_line(&framer, line, &length);
            if (result == FRAMER_NEED_MORE_DATA) break;
            if (result == FRAMER_LINE_TOO_LONG) {
                log_info("fd=%d %s RECV (dòng quá dài, bỏ qua)", client->fd, client->peer);
                request_t too_long = { "0", "" };
                send_error(client, &too_long, S_LINE_TOO_LONG, "Dòng quá dài");
                continue;
            }
            process_line(client, line);
        }
    }
    auth_disconnect(client);
    log_info("fd=%d %s CLOSE", client->fd, client->peer);
}

static void *client_thread(void *arg) {
    client_t *client = arg;
    handle_client(client);
    pthread_mutex_lock(&client->send_mutex);
    client->open = false;
    close(client->fd);
    pthread_mutex_unlock(&client->send_mutex);
    pthread_mutex_lock(&clients_mutex);
    client->in_use = false;
    active_clients--;
    pthread_mutex_unlock(&clients_mutex);
    return NULL;
}

static client_t *reserve_client(void) {
    client_t *found = NULL;
    pthread_mutex_lock(&clients_mutex);
    if (active_clients < g_max_clients) {
        for (int i = 0; i < MAX_CLIENTS; i++) {
            if (!clients[i].in_use) {
                found = &clients[i];
                found->in_use = true;
                active_clients++;
                break;
            }
        }
    }
    pthread_mutex_unlock(&clients_mutex);
    return found;
}

static void reject_full(int fd) {
    const char *message = "RES|0|903|Server da du so client toi da\n";
    send_all(fd, message, strlen(message));
    close(fd);
}

int main(int argc, char *argv[]) {
    if (argc < 2 || (g_port = atoi(argv[1])) < 1 || g_port > 65535) {
        fprintf(stderr, "Usage: %s <port> [max_clients] [hold_seconds] [log_file] [now]\n", argv[0]);
        return 1;
    }
    if (argc > 2) {
        g_max_clients = atoi(argv[2]);
        if (g_max_clients < 1 || g_max_clients > MAX_CLIENTS) g_max_clients = MAX_CLIENTS;
    }
    if (argc > 3) g_hold_seconds = parse_hold_seconds(argv[3]);
    if (argc > 4) g_log_path = argv[4];
    if (argc > 5) g_fixed_now = atol(argv[5]);
    if (argc > 6) g_http_port = atoi(argv[6]);
    if (argc > 7) snprintf(g_secret, sizeof(g_secret), "%s", argv[7]);
    for (int i = 0; i < MAX_CLIENTS; i++) pthread_mutex_init(&clients[i].send_mutex, NULL);
    auth_init();
    load_flights("flights.txt");
    load_tickets("tickets.txt");
    if (g_http_port > 0) {
        pthread_t http_thread;
        pthread_create(&http_thread, NULL, http_accept_thread, NULL);
        pthread_detach(http_thread);
    }
    pthread_t sweeper;
    pthread_create(&sweeper, NULL, expiry_thread, NULL);
    pthread_detach(sweeper);
    log_init(g_log_path);
    log_info("Server chạy ở cổng %d", g_port);

    int listener = socket(AF_INET, SOCK_STREAM, 0);
    int enable = 1;
    setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &enable, sizeof(enable));
    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_port = htons((uint16_t)g_port);
    addr.sin_addr.s_addr = INADDR_ANY;
    if (bind(listener, (struct sockaddr *)&addr, sizeof(addr)) == -1 || listen(listener, 64) == -1) {
        perror("bind/listen");
        return 1;
    }
    while (1) {
        struct sockaddr_in peer_addr;
        socklen_t peer_len = sizeof(peer_addr);
        int fd = accept(listener, (struct sockaddr *)&peer_addr, &peer_len);
        if (fd == -1) {
            if (errno != EINTR && errno != ECONNABORTED) usleep(100000);
            continue;
        }
        client_t *client = reserve_client();
        if (client == NULL) {
            reject_full(fd);
            continue;
        }
        client->fd = fd;
        client->state = STATE_CONNECTED;
        client->user = -1;
        client->should_close = false;
        client->open = true;
        char ip[INET_ADDRSTRLEN];
        inet_ntop(AF_INET, &peer_addr.sin_addr, ip, sizeof(ip));
        snprintf(client->peer, sizeof(client->peer), "%s:%d", ip, ntohs(peer_addr.sin_port));
        pthread_t thread;
        if (pthread_create(&thread, NULL, client_thread, client) != 0) {
            pthread_mutex_lock(&client->send_mutex);
            client->open = false;
            close(fd);
            pthread_mutex_unlock(&client->send_mutex);
            pthread_mutex_lock(&clients_mutex);
            client->in_use = false;
            active_clients--;
            pthread_mutex_unlock(&clients_mutex);
            continue;
        }
        pthread_detach(thread);
    }
}
