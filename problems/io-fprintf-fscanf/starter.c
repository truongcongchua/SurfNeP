#include <stdio.h>
#include <string.h>

#include "scores.h"

// Không viết main(): bộ chấm có main riêng gọi các hàm này.
int save_scores(const char *path, const Score *a, int n) {
    // TODO: fopen "w", fprintf "%s %d %.2f\n" cho từng bản ghi, fclose
    (void)path; (void)a; (void)n;
    return -1;
}

int append_score(const char *path, const Score *s) {
    // TODO: fopen "a", fprintf một dòng, fclose
    (void)path; (void)s;
    return -1;
}

int load_scores(const char *path, Score *a, int max) {
    // TODO: fopen "r"; while (n < max && fscanf(...) == 3) n++; fclose
    (void)path; (void)a; (void)max;
    return -1;
}
