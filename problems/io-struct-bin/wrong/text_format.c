// SAI có chủ đích: lưu dạng văn bản (fprintf/fscanf) thay vì ảnh nhị phân của struct.
#include <stdio.h>

#include "rec.h"

int save_bin(const char *path, const Rec *a, int n) {
    FILE *f = fopen(path, "w");
    if (!f) return -1;
    for (int i = 0; i < n; i++) fprintf(f, "%d %s %f\n", a[i].id, a[i].name, a[i].balance);
    fclose(f);
    return n;
}

int load_bin(const char *path, Rec *a, int max) {
    FILE *f = fopen(path, "r");
    if (!f) return -1;
    int n = 0;
    while (n < max && fscanf(f, "%d %23s %lf", &a[n].id, a[n].name, &a[n].balance) == 3) n++;
    fclose(f);
    return n;
}
