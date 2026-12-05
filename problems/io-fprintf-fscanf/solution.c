// Lời giải mẫu: "w" cho save, "a" cho append; load lặp theo giá trị trả về của fscanf và chặn bởi max.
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
    FILE *f = fopen(path, "a");
    if (!f) return -1;
    fprintf(f, "%s %d %.2f\n", s->name, s->age, s->score);
    fclose(f);
    return 0;
}

int load_scores(const char *path, Score *a, int max) {
    FILE *f = fopen(path, "r");
    if (!f) return -1;
    int n = 0;
    while (n < max && fscanf(f, "%31s %d %lf", a[n].name, &a[n].age, &a[n].score) == 3) n++;
    fclose(f);
    return n;
}
