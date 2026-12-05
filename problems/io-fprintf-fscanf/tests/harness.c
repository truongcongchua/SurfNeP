// Harness của bộ chấm cho bài io-fprintf-fscanf. Kịch bản stdin, mỗi dòng một lệnh:
//   W/GEN/CAT/HASH/EXISTS/MODE/RM/REPEAT như bài io-fopen-copy
//   SAVE <tệp> <n>        theo sau là n dòng "tên tuổi điểm"; gọi save_scores, in ret
//   APPEND <tệp> <tên> <tuổi> <điểm>   gọi append_score, in ret
//   LOAD <tệp> <max>      gọi load_scores với mảng max phần tử (có canary phía sau); in ret rồi từng bản ghi
#include "iolib.h"
#include "scores.h"

int save_scores(const char *path, const Score *a, int n);
int append_score(const char *path, const Score *s);
int load_scores(const char *path, Score *a, int max);

static int exec(char *line, int quiet);

static int read_records(int n, Score *a) {
    char *l = NULL;
    size_t cap = 0;
    for (int i = 0; i < n; i++) {
        memset(&a[i], 0, sizeof a[i]);
        if (getline(&l, &cap, stdin) <= 0) break;
        sscanf(l, "%31s %d %lf", a[i].name, &a[i].age, &a[i].score);
    }
    free(l);
    return n;
}

static int exec(char *line, int quiet) {
    char a[256], name[64];
    int n, age, ret = 0;
    double sc;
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
        Score *arr = calloc((size_t)n + 1, sizeof *arr);
        read_records(n, arr);
        ret = save_scores(a, arr, n);
        free(arr);
        if (!quiet) printf("ret=%d\n", ret);
    } else if (!strncmp(line, "APPEND ", 7) && sscanf(line, "APPEND %255s %63s %d %lf", a, name, &age, &sc) == 4) {
        Score s;
        memset(&s, 0, sizeof s);
        snprintf(s.name, sizeof s.name, "%s", name);
        s.age = age;
        s.score = sc;
        ret = append_score(a, &s);
        if (!quiet) printf("ret=%d\n", ret);
    } else if (!strncmp(line, "LOAD ", 5) && sscanf(line, "LOAD %255s %d", a, &n) == 2) {
        Score *arr = malloc(((size_t)n + 1) * sizeof *arr);
        memset(arr, 0xAA, ((size_t)n + 1) * sizeof *arr);
        ret = load_scores(a, arr, n);
        if (!quiet) {
            printf("ret=%d\n", ret);
            for (int i = 0; i < ret && i < n; i++) printf("%d: %s %d %.2f\n", i, arr[i].name, arr[i].age, arr[i].score);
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
