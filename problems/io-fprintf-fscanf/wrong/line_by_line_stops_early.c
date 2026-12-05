// SAI có chủ đích: đọc bằng fgets+sscanf nên dòng trống làm dừng sớm; append đọc lại cả tệp (mảng cố định 2000 bản ghi).
#include <stdio.h>
#include <string.h>

#include "scores.h"

int save_scores(const char *path, const Score *a, int n) {
    FILE *f = fopen(path, "w");
    if (!f) return -1;
    for (int i = 0; i < n; i++) fprintf(f, "%s %d %.2f\n", a[i].name, a[i].age, a[i].score);
    fclose(f);
    return n;
}

int append_score(const char *path, const Score *s) {
    static Score old[2000];
    int k = 0;
    FILE *r = fopen(path, "r");
    if (r) {
        char line[200];
        while (k < 2000 && fgets(line, sizeof line, r) && sscanf(line, "%31s %d %lf", old[k].name, &old[k].age, &old[k].score) == 3) k++;
        fclose(r);
    }
    old[k++] = *s;
    return save_scores(path, old, k) < 0 ? -1 : 0;
}

int load_scores(const char *path, Score *a, int max) {
    FILE *f = fopen(path, "r");
    if (!f) return -1;
    char line[200];
    int n = 0;
    while (n < max && fgets(line, sizeof line, f)) {
        if (sscanf(line, "%31s %d %lf", a[n].name, &a[n].age, &a[n].score) != 3) break;
        n++;
    }
    fclose(f);
    return n;
}
