#include<stdio.h>
#include<string.h>
#include<stdlib.h>
#include<ctype.h>
#include <signal.h>       // signal
#include <unistd.h>       // close
#include <sys/socket.h>   // socket, bind, listen, accept, send, recv
#include <arpa/inet.h>    // sockaddr_in, htons
#include <pthread.h>
#include <stdint.h>     // intptr_t

#define MAX_CLIENT 32
#define MAX_ACC 32
int so_client = 0;
pthread_mutex_t mtx = PTHREAD_MUTEX_INITIALIZER;

struct sanPham{
    char ma[10];
    char ten[30];
    int gia;
    int tonKho;
};

struct sanPham kho[3] = {
    {"P01", "Mouse", 100000, 10},
    {"P02", "Keyboard", 200000, 20},
    {"P03", "Monitor", 2000000, 5},
};

struct Account{
    char username[10];
};

struct Account accs[33] = {
    {"user01"}, {"user02"}, {"user03"}, {"user04"}, {"user05"}, {"user06"}, {"user07"}, {"user08"},
    {"user09"}, {"user10"}, {"user11"}, {"user12"}, {"user13"}, {"user14"}, {"user15"}, {"user16"},
    {"user17"}, {"user18"}, {"user19"}, {"user20"}, {"user21"}, {"user22"}, {"user23"}, {"user24"},
    {"user25"}, {"user26"}, {"user27"}, {"user28"}, {"user29"}, {"user30"}, {"user31"}, {"user32"}
};

int dang_nhap(const char *ten){ // is_valid_
    char mau[32];
    for(int i = 1; i <= 32; i++){
        sprintf(mau, "user%02d", i);
        if(strcmp(mau, ten) == 0){
            return i-1;
        }
    }
    return -1;
}

int doc_so_luong(const char *tonKho){
    int len = strlen(tonKho);
    if(len < 1 || len > 9) return -1;
    for(int i = 0; i < len; i++){
        if(!isdigit((unsigned char)tonKho[i])) return -1;
    }
    int so = atoi(tonKho);
    return so >= 1 ? so : -1;
}

int tim_san_pham(const char * ma){
    for(int i = 0; i < 3; i++){
        if(strcmp(ma, kho[i].ma) == 0) return i;
    }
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
        int target_acc = dang_nhap(tok[1]);
        if (target_acc != -1){
            strcpy(out, "200 OK\n");
            *da_dang_nhap = target_acc;
        } else {
            strcpy(out, "403 INVALID_ACCOUNT\n");
        }
        return 0;
    }
    //LIST
    if((strcmp(tok[0], "LIST") == 0) && n == 1){
        if(*da_dang_nhap == -1){
            strcpy(out, "401 NOT_LOGGED_IN\n");
            return 0;
        }
        int len = sprintf(out, "200 OK\n");
        pthread_mutex_lock(&mtx);
        for(int i = 0; i < 3; i++){
            len += sprintf(out + len, "%s|%s|%d|%d\n", kho[i].ma, kho[i].ten, kho[i].gia, kho[i].tonKho);
        }
        pthread_mutex_unlock(&mtx);
        sprintf(out + len, "END\n");
        return 0;
    }
    //ORDER
    if((strcmp(tok[0], "ORDER") == 0) && n == 3){
        int sl = doc_so_luong(tok[2]);
        if (sl == -1) return 0;              // out đang là 400
        if (*da_dang_nhap == -1) {
            strcpy(out, "401 NOT_LOGGED_IN\n");
            return 0;
        }
        int i = tim_san_pham(tok[1]);
        if (i == -1) {
            strcpy(out, "404 PRODUCT_NOT_FOUND\n");
            return 0;
        }
        pthread_mutex_lock(&mtx);
        if (sl > kho[i].tonKho) {
            strcpy(out, "409 INSUFFICIENT_STOCK\n");
            pthread_mutex_unlock(&mtx);
            return 0;
        }

        kho[i].tonKho -= sl;
        pthread_mutex_unlock(&mtx);
        sprintf(out, "200 OK %d\n", kho[i].gia * sl);
        return 0;
    }
    return 0;
}

void gui(int fd, const char * s){
    int tong = strlen(s);
    int da_gui = 0;
    while(da_gui < tong){
        int k = send(fd, s + da_gui, tong - da_gui, 0);
        if(k <= 0) return;
        da_gui += k;
    }
}

int doc_dong(int fd, char *buf, int size){
    int n = 0;
    char c;
    while(recv(fd, &c, 1, 0) == 1){
        if(c == '\n'){
            if(n > 0 && buf[n-1] == '\r') n = n - 1;
            buf[n] = '\0';
            return 1;
        }
        if(n < size - 1){
            buf[n] = c;
            n = n + 1;
        }        
    }
    return 0;
}

void *phuc_vu(void *arg){
    int fd = *(int*)arg;
    free(arg);
    gui(fd, "200 OK\n");
    char line[1024];
    char out[1024];
    int da_dang_nhap = -1;
    while(doc_dong(fd, line, sizeof line)){
        int thoat = xu_ly_chuoi(line, &da_dang_nhap, out);  // tính câu trả lời
        gui(fd, out);                                   // gửi câu trả lời
        if(thoat) break;                                    // QUIT thì dừng
    }

    pthread_mutex_lock(&mtx);
    so_client--;
    pthread_mutex_unlock(&mtx);
    while (recv(fd, line, sizeof line, MSG_DONTWAIT) > 0);
    close(fd);
    return NULL;
}

int main(int argc, char * argv[]){
    if (argc != 2) {
        fprintf(stderr, "usage: %s <port>\n", argv[0]);
        return 1;
    }
    signal(SIGPIPE, SIG_IGN);
    //socket
    int listener = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if(listener < 0){
        perror("socket");
        exit(EXIT_FAILURE);
    }
    int opt = 1;
    setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof opt);
    //bind
    struct sockaddr_in addr = {0};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(atoi(argv[1]));
    addr.sin_addr.s_addr = INADDR_ANY;
    if(bind(listener, (struct sockaddr*)&addr, sizeof addr) == -1){
        perror("bind");
        close(listener);
        exit(EXIT_FAILURE);
    }
    //listen
    if(listen(listener, 64) == -1){
        perror("listen");
        close(listener);
        exit(EXIT_FAILURE);
    }

    while(1){
        int client = accept(listener, NULL, NULL);
        if(client == -1){
            perror("accept");
            continue;
        }
        pthread_mutex_lock(&mtx);
        int con_cho = so_client < MAX_CLIENT;
        if (con_cho) so_client++;
        pthread_mutex_unlock(&mtx);
        if (!con_cho) {
            gui(client, "503 SERVER_BUSY\n");
            close(client);
            continue;
        }

        int *arg = malloc(sizeof(int));
        *arg = client;

        pthread_t t;
        if(pthread_create(&t, NULL, phuc_vu, arg) != 0){
            free(arg);
            pthread_mutex_lock(&mtx);
            so_client--;
            pthread_mutex_unlock(&mtx);
            close(client);
            continue;
        }
        pthread_detach(t);
    }
    return 0;
}