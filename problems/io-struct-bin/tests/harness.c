// Harness của bộ chấm cho bài io-struct-bin. Kịch bản stdin, mỗi dòng một lệnh:
//   W/GEN/CAT/HASH/EXISTS/MODE/RM/REPEAT như bài io-fopen-copy
//   SAVE <tệp> <n>      theo sau là n dòng "id tên số_dư"; gọi save_bin, in ret
//   LOAD <tệp> <max>    gọi load_bin với mảng max phần tử (có canary phía sau); in ret rồi từng bản ghi
#include "iolib.h"
#include "rec.h"

int save_bin(const char *path, const Rec *a, int n);
int load_bin(const char *path, Rec *a, int max);

static int exec(char *line, int quiet);

static void read_records(int n, Rec *a) {
    char *l = NULL;
    size_t cap = 0;
    for (int i = 0; i < n; i++) {
        memset(&a[i], 0, sizeof a[i]);
        if (getline(&l, &cap, stdin) <= 0) break;
        char name[64] = "";
        int id = 0;
        double bal = 0;
        sscanf(l, "%d %63s %lf", &id, name, &bal);
        a[i].id = id;
        snprintf(a[i].name, sizeof a[i].name, "%s", name);
        a[i].balance = bal;
    }
    free(l);
}

static int exec(char *line, int quiet) {
    char a[256];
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
    } else if (!strncmp(line, "SAVE ", 5) && sscanf(line, "SAVE %255s %d", a, &n) == 2) {
        Rec *arr = calloc((size_t)n + 1, sizeof *arr);
        read_records(n, arr);
        ret = save_bin(a, arr, n);
        free(arr);
        if (!quiet) printf("ret=%d\n", ret);
    } else if (!strncmp(line, "LOAD ", 5) && sscanf(line, "LOAD %255s %d", a, &n) == 2) {
        Rec *arr = malloc(((size_t)n + 1) * sizeof *arr);
        memset(arr, 0xAA, ((size_t)n + 1) * sizeof *arr);
        ret = load_bin(a, arr, n);
        if (!quiet) {
            printf("ret=%d\n", ret);
            for (int i = 0; i < ret && i < n; i++) printf("%d: %d %.23s %.2f\n", i, arr[i].id, arr[i].name, arr[i].balance);
            unsigned char *p = (unsigned char *)&arr[n];
            int bad = 0;
            for (size_t i = 0; i < sizeof *arr; i++) bad |= p[i] != 0xAA;
            if (bad) printf("OVERFLOW\n");
        }
        free(arr);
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
