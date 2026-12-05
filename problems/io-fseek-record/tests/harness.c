// Harness của bộ chấm cho bài io-fseek-record. Kịch bản stdin, mỗi dòng một lệnh:
//   W/GEN/CAT/HASH/EXISTS/MODE/RM/REPEAT như bài io-fopen-copy
//   MK <tệp> <n>                    tạo tệp n bản ghi (id=i, name="n<i>", balance=i*1.5) bằng stdio của bộ chấm
//   COUNT <tệp>                     gọi rec_count, in ret
//   GETR <tệp> <idx>                gọi rec_get, in ret rồi bản ghi nếu ret == 0
//   PUTR <tệp> <idx> <id> <tên> <số dư>   gọi rec_put, in ret
#include "iolib.h"
#include "rec.h"

int rec_count(const char *path);
int rec_get(const char *path, int idx, Rec *out);
int rec_put(const char *path, int idx, const Rec *r);

static int exec(char *line, int quiet) {
    char a[256], name[64];
    int n, idx, id, ret = 0;
    double bal;
    unsigned long sz;
    unsigned seed;
    if (!strncmp(line, "W ", 2)) {
        char *nm = line + 2, *sp = strchr(nm, ' ');
        if (!sp) return 0;
        *sp = 0;
        unsigned char *buf = malloc(strlen(sp + 1) / 2 + 1);
        size_t k = io_unhex(sp + 1, buf);
        io_write_file(nm, buf, k, "wb");
        free(buf);
    } else if (!strncmp(line, "GEN ", 4) && sscanf(line, "GEN %255s %lu %u", a, &sz, &seed) == 3) {
        io_gen_file(a, sz, seed);
    } else if (!strncmp(line, "MK ", 3) && sscanf(line, "MK %255s %d", a, &n) == 2) {
        FILE *f = fopen(a, "wb");
        for (int i = 0; i < n; i++) {
            Rec r;
            memset(&r, 0, sizeof r);
            r.id = i;
            snprintf(r.name, sizeof r.name, "n%d", i);
            r.balance = i * 1.5;
            fwrite(&r, sizeof r, 1, f);
        }
        fclose(f);
    } else if (!strncmp(line, "COUNT ", 6) && sscanf(line, "COUNT %255s", a) == 1) {
        ret = rec_count(a);
        if (!quiet) printf("ret=%d\n", ret);
    } else if (!strncmp(line, "GETR ", 5) && sscanf(line, "GETR %255s %d", a, &idx) == 2) {
        Rec r;
        memset(&r, 0xAA, sizeof r);
        ret = rec_get(a, idx, &r);
        if (!quiet) {
            printf("ret=%d\n", ret);
            if (ret == 0) printf("rec: %d %.23s %.2f\n", r.id, r.name, r.balance);
        }
    } else if (!strncmp(line, "PUTR ", 5) && sscanf(line, "PUTR %255s %d %d %63s %lf", a, &idx, &id, name, &bal) == 5) {
        Rec r;
        memset(&r, 0, sizeof r);
        r.id = id;
        snprintf(r.name, sizeof r.name, "%s", name);
        r.balance = bal;
        ret = rec_put(a, idx, &r);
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
    } else if (!strncmp(line, "CAT ", 4) && sscanf(line, "CAT %255s", a) == 1) {
        io_cat(a);
    } else if (!strncmp(line, "HASH ", 5) && sscanf(line, "HASH %255s", a) == 1) {
        io_hash(a);
    } else if (!strncmp(line, "EXISTS ", 7) && sscanf(line, "EXISTS %255s", a) == 1) {
        printf("EXISTS %s %d\n", a, io_exists(a));
    } else if (!strncmp(line, "MODE ", 5) && sscanf(line, "MODE %255s", a) == 1) {
        io_mode(a);
    } else if (!strncmp(line, "RM ", 3) && sscanf(line, "RM %255s", a) == 1) {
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
