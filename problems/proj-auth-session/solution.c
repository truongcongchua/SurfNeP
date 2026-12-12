// Lời giải mẫu proj-auth-session — sinh từ judge/proj/mini_server.c (tính năng: AUTH, LOG)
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
    for (int i = 0; i < MAX_CLIENTS; i++) pthread_mutex_init(&clients[i].send_mutex, NULL);
    auth_init();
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
