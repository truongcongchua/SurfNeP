#define _GNU_SOURCE
#include<stdio.h>
#include<string.h>
#include<stdlib.h>
#include<ctype.h>


struct sanPham{
    char ma[8];
    char ten[32];
    int gia;
    int tonKho;
};

struct sanPham kho[3] = {
    {"P01", "Mouse", 100000, 10},
    {"P02", "Keyboard", 200000, 20},
    {"P03", "Monitor", 2000000, 5},
};

int dang_nhap(const char *ten){
    char mau[32];
    for(int i = 1; i <= 32; i++){
        sprintf(mau, "user%02d", i);
        if(strcmp(mau, ten) == 0) return 1;
    }
    return 0;
}

int doc_so_luong(const char *tonKho) {
    int len = strlen(tonKho);
    if (len < 1 || len > 9) return -1;
    for (int i = 0; i < len; i++)
        if (!isdigit((unsigned char)tonKho[i])) return -1;
    int so = atoi(tonKho);
    return so >= 1 ? so : -1;
}

int tim_san_pham(const char *ma) {
    for (int i = 0; i < 3; i++)
        if (strcmp(kho[i].ma, ma) == 0) return i;
    return -1;
}

int xu_ly_chuoi(char *line, int *da_dang_nhap, char *out){
    char *tok[4], *save = NULL;
    int n =0;
    char *t = strtok_r(line, " ", &save);
    while (t != NULL && n < 4){
        tok[n] = t;
        n++;
        t = strtok_r(NULL, " ", &save);
    }

    strcpy(out, "400 BAD_REQUEST\n");
    if(n == 0) return 0;
    //QUIT
    if((strcmp(tok[0], "QUIT") == 0) && n == 1){
        strcpy(out, "200 OK\n");
        return 1;
    }
    //LOGIN
    if((strcmp(tok[0], "LOGIN") == 0) && n == 2){
        if(dang_nhap(tok[1])){
            strcpy(out, "200 OK\n");
            *da_dang_nhap = 1;
        } else {
            strcpy(out, "403 INVALID_ACCOUNT\n");
        }
        return 0;
    }
    //LIST
    if((strcmp(tok[0], "LIST") == 0) && n == 1){
        if(!*da_dang_nhap){
            strcpy(out, "401 NOT_LOGGED_IN\n");
            return 0;
        }
        int len = sprintf(out, "200 OK\n");
        for(int i = 0; i < 3; i++){
            len += sprintf(out + len, "%s|%s|%d|%d\n", kho[i].ma, kho[i].ten, kho[i].gia, kho[i].tonKho);
        }
        sprintf(out + len, "END\n");
        return 0;
    }
    //ORDER
    if((strcmp(tok[0], "ORDER") == 0) && n == 3){
        int sl = doc_so_luong(tok[2]);
        if (sl == -1) return 0;              // out đang là 400
        if (!*da_dang_nhap) {
            strcpy(out, "401 NOT_LOGGED_IN\n");
            return 0;
        }
        int i = tim_san_pham(tok[1]);
        if (i == -1) {
            strcpy(out, "404 PRODUCT_NOT_FOUND\n");
            return 0;
        }
        if (sl > kho[i].tonKho) {
            strcpy(out, "409 INSUFFICIENT_STOCK\n");
            return 0;
        }
        kho[i].tonKho -= sl;
        sprintf(out, "200 OK %d\n", kho[i].gia * sl);
        return 0;
    }
    return 0;
}



int main(int argv, char *argc[]){
    char line[8192];
    char out[1024];
    int da_dang_nhap = 0;
    printf("200 OK\n");
    while(fgets(line, sizeof line, stdin)){
        int len = strcspn(line, "\n");      // chỉ tìm \n: len = 6
        line[len] = '\0';                   // cắt \n, còn QUIT\r\r
        if (len > 0 && line[len - 1] == '\r') // ký tự cuối có phải \r không?
        line[len - 1] = '\0';           // có: bỏ đúng một cái, còn QUIT\r
        int thoat = xu_ly_chuoi(line, &da_dang_nhap, out);
        printf("%s", out);
        if(thoat) break;
    }
    return 0;
}