// Harness của bộ chấm cho bài io-bin-db. Kịch bản stdin, mỗi dòng một lệnh:
//   W/GEN/CAT/HASH/EXISTS/MODE/RM/REPEAT như bài io-fopen-copy
//   MKB <tệp> <n>               tạo tệp n hàng (id=i+1, name="u<i>", balance=i*2.5, deleted=0)
//   RUN <tệp csdl> <tệp lệnh>   mở tệp lệnh "r", gọi bindb_run(csdl, in, out), in "ret=<giá trị>" (out là stdout; trong REPEAT là /dev/null)
//   DUMP <tệp>                  in kích thước rồi từng hàng của tệp nhị phân
#include "bindb.h"
#include "iolib.h"

int bindb_run(const char *path, FILE *in, FILE *out);

static int exec(char *line, int quiet) {
    char a[256], b[256];
    int n, ret = 0;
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
    } else if (!strncmp(line, "MKB ", 4) && sscanf(line, "MKB %255s %d", a, &n) == 2) {
        FILE *f = fopen(a, "wb");
        for (int i = 0; i < n; i++) {
            Row r;
            memset(&r, 0, sizeof r);
            r.id = i + 1;
            snprintf(r.name, sizeof r.name, "u%d", i);
            r.balance = i * 2.5;
            fwrite(&r, sizeof r, 1, f);
        }
        fclose(f);
    } else if (!strncmp(line, "RUN ", 4) && sscanf(line, "RUN %255s %255s", a, b) == 2) {
        FILE *in = fopen(b, "r");
        FILE *out = quiet ? fopen("/dev/null", "w") : stdout;
        if (!in || !out) {
            printf("HARNESS_ERROR\n");
            return 0;
        }
        fflush(stdout);
        ret = bindb_run(a, in, out);
        if (quiet) fclose(out);
        else fflush(out);
        fclose(in);
        if (!quiet) printf("ret=%d\n", ret);
    } else if (!strncmp(line, "DUMP ", 5) && sscanf(line, "DUMP %255s", a) == 1) {
        size_t len;
        unsigned char *d = io_slurp(a, &len);
        if (!d) {
            printf("DUMP %s MISSING\n", a);
        } else {
            printf("SIZE %zu\n", len);
            for (size_t i = 0; i + sizeof(Row) <= len; i += sizeof(Row)) {
                Row r;
                memcpy(&r, d + i, sizeof r);
                printf("row %zu: %d %.23s %.2f %d\n", i / sizeof(Row), r.id, r.name, r.balance, r.deleted);
            }
            if (len % sizeof(Row)) printf("TAIL %zu\n", len % sizeof(Row));
            free(d);
        }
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
