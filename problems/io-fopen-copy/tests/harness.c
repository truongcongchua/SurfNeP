// Harness của bộ chấm cho bài io-fopen-copy. stdin là một kịch bản, mỗi dòng một lệnh:
//   W <tên> <hex|->       tạo tệp với nội dung hex ("-" là rỗng)     GEN <tên> <số byte> <seed>   tạo tệp giả ngẫu nhiên
//   CALL <src> <dst>      gọi copy_upper, in "ret=<giá trị>"          REPEAT <n> CALL ...         gọi n lần, in giá trị đầu và cuối
//   CAT <tên> | HASH <tên> | EXISTS <tên> | MODE <tên> | RM <tên>     xem/xoá tệp
#include "iolib.h"

int copy_upper(const char *src, const char *dst);

static int exec(char *line, int quiet) {
    char a[256], b[256];
    unsigned long n;
    unsigned seed;
    int ret = 0;
    if (!strncmp(line, "W ", 2)) {
        char *name = line + 2, *sp = strchr(name, ' ');
        if (!sp) return 0;
        *sp = 0;
        unsigned char *buf = malloc(strlen(sp + 1) / 2 + 1);
        size_t k = io_unhex(sp + 1, buf);
        io_write_file(name, buf, k, "wb");
        free(buf);
    } else if (sscanf(line, "GEN %255s %lu %u", a, &n, &seed) == 3 && !strncmp(line, "GEN ", 4)) {
        io_gen_file(a, n, seed);
    } else if (sscanf(line, "CALL %255s %255s", a, b) == 2 && !strncmp(line, "CALL ", 5)) {
        ret = copy_upper(a, b);
        if (!quiet) printf("ret=%d\n", ret);
    } else if (!strncmp(line, "REPEAT ", 7)) {
        char *rest = line + 7;
        int times = (int)strtol(rest, &rest, 10);
        while (*rest == ' ') rest++;
        int first = 0, last = 0;
        for (int i = 0; i < times; i++) {
            char copy[1024];
            snprintf(copy, sizeof copy, "%s", rest);
            last = exec(copy, 1);
            if (i == 0) first = last;
        }
        printf("REPEAT %d first=%d last=%d\n", times, first, last);
    } else if (sscanf(line, "CAT %255s", a) == 1 && !strncmp(line, "CAT ", 4)) {
        io_cat(a);
    } else if (sscanf(line, "HASH %255s", a) == 1 && !strncmp(line, "HASH ", 5)) {
        io_hash(a);
    } else if (sscanf(line, "EXISTS %255s", a) == 1 && !strncmp(line, "EXISTS ", 7)) {
        printf("EXISTS %s %d\n", a, io_exists(a));
    } else if (sscanf(line, "MODE %255s", a) == 1 && !strncmp(line, "MODE ", 5)) {
        io_mode(a);
    } else if (sscanf(line, "RM %255s", a) == 1 && !strncmp(line, "RM ", 3)) {
        remove(a);
    }
    return ret;
}

int main(void) {
    umask(022);
    char *line = NULL;
    size_t cap = 0;
    ssize_t k;
    while ((k = getline(&line, &cap, stdin)) > 0) {
        while (k > 0 && (line[k - 1] == '\n' || line[k - 1] == '\r')) line[--k] = 0;
        if (k == 0) continue;
        exec(line, 0);
        fflush(stdout);
    }
    free(line);
    return 0;
}
