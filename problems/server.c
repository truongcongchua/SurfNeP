#include<stdio.h>
#include<string.h>
#include<stdlib.h>
#include<ctype.h>
#include <signal.h>       // signal
#include <unistd.h>       // close
#include <sys/socket.h>   // socket, bind, listen, accept, send, recv
#include <arpa/inet.h>    // sockaddr_in, htons
#include <pthread.h>
#include <stdint.h>    

#define MAX_CLIENT 32
int so_client = 0;
pthread_mutex_t mtx = PTHREAD_MUTEX_INITIALIZER;// intptr_t

struct users{
	char username[10];
	char mk[2];
};

struct users user[33] = {
	{"user01", "1"}, {"user02", "1"}, {"user03", "1"}, {"user04", "1"}, {"user05", "1"}, {"user06", "1"}, {"user07", "1"}, {"user08", "1"},
	{"user09", "1"}, {"user10", "1"}, {"user11", "1"}, {"user12", "1"}, {"user13", "1"}, {"user14", "1"}, {"user15", "1"}, {"user16", "1"},
	{"user17", "1"}, {"user18", "1"}, {"user19", "1"}, {"user20", "1"}, {"user21", "1"}, {"user22", "1"}, {"user23", "1"}, {"user24", "1"}, 
	{"user25", "1"}, {"user26", "1"}, {"user27", "1"}, {"user28", "1"}, {"user29", "1"}, {"user30", "1"}, {"user31", "1"}, {"user32", "1"},
};

int parking_status[20] = {0};
int dang_online[32] = {0}; 

int dang_nhap(const char *ten, const char *password){ // is_valid_
    char mau1[10];
    char mau2[2];
    for(int i = 0; i <= 31; i++){
        sprintf(mau1, user[i].username);
        sprintf(mau2, user[i].mk);
        if((strcmp(mau1, ten) == 0) && (strcmp(mau2, password) == 0)){
            return i;
        }
    }
    return -1;
}

int my_slot(int tk){
    for(int i = 0; i < 20; i++){
        if(parking_status[i] == tk + 1) return i + 1;
    }
    return -1;
}

int park(int s, int tk){
    if(my_slot(tk) != -1) return -1;        // tài khoản đã đỗ chỗ khác
    if(parking_status[s] != 0) return -2;   // chỗ đã có người
    parking_status[s] = tk + 1;             // ghi chủ chỗ
    return 0;
}

int doc_so_cho(const char *s){
    int len = strlen(s);
    if(len < 1 || len > 2) return -1;
    for(int i = 0; i < len; i++){
        if(!isdigit((unsigned char)s[i])) return -1;
    }
    int so = atoi(s);
    return (so >= 1 && so <= 20) ? so - 1 : -1;
}

// GỌI KHI ĐANG GIỮ KHÓA.
int leave(int s, int tk){
    if(parking_status[s] != tk + 1) return -1;   // chỗ trống hoặc của người khác
    parking_status[s] = 0;
    return 0;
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
    if((strcmp(tok[0], "LOGIN") == 0) && n == 3){
                if(*da_dang_nhap != -1){
            strcpy(out, "409 CONFLICT\n");
            return 0;
        }
        int target_acc = dang_nhap(tok[1], tok[2]);
        if(target_acc == -1){
            strcpy(out, "401 UNAUTHORIZED\n");
            return 0;
        }
        pthread_mutex_lock(&mtx);
        int ban = dang_online[target_acc];
        if(ban == 0){
            dang_online[target_acc] = 1;
        }
        pthread_mutex_unlock(&mtx);

        if(ban == 1){
            strcpy(out, "409 CONFLICT\n");
        } else {
            strcpy(out, "200 OK\n");
            *da_dang_nhap = target_acc;
        }
        return 0;
    }
    //PARK
    if((strcmp(tok[0], "PARK") == 0) && n == 2){
        if(*da_dang_nhap == -1){
            strcpy(out, "401 UNAUTHORIZED\n");
            return 0;
        }
        int y = doc_so_cho(tok[1]);
        if(y == -1) return 0;
        pthread_mutex_lock(&mtx);
        int x = park(y, *da_dang_nhap);
        pthread_mutex_unlock(&mtx);

        if(x == -1) strcpy(out, "409 CONFLICT\n");
        else if(x == -2) strcpy(out, "409 CONFLICT SLOT_OCCUPIED\n");
        else sprintf(out, "200 OK %d\n", y + 1);
        return 0;
    }
    //LEAVE
    if((strcmp(tok[0], "LEAVE") == 0) && n == 2){
        if(*da_dang_nhap == -1){
            strcpy(out, "401 UNAUTHORIZED\n");
            return 0;
        }
        int y = doc_so_cho(tok[1]);
        if(y == -1) return 0;
        pthread_mutex_lock(&mtx);
        int x = leave(y, *da_dang_nhap);
        pthread_mutex_unlock(&mtx);

        if(x == -1) strcpy(out, "409 CONFLICT\n");
        else sprintf(out, "200 OK %d\n", y + 1);
        return 0;
    }
    //LIST
    if((strcmp(tok[0], "LIST") == 0) && n == 1){
        if(*da_dang_nhap == -1){
            strcpy(out, "401 UNAUTHORIZED\n");
            return 0;
        }
        int len = sprintf(out, "200 OK ");
        pthread_mutex_lock(&mtx);
        for(int i = 0; i < 20; i++){
            const char *status = "FREE";
            if(parking_status[i] != 0){
                status = "OCCUPIED";
            }
            len += sprintf(out + len, "%d:%s", i + 1, status);
            if(i < 19){
                len += sprintf(out + len, ",");
            }
        }
        pthread_mutex_unlock(&mtx);
        sprintf(out + len, "\n");
        return 0;
    }
    //MY_SLOT
    if((strcmp(tok[0], "MY_SLOT") == 0) && n == 1){
        if(*da_dang_nhap == -1){
            strcpy(out, "401 UNAUTHORIZED\n");
            return 0;
        }
        pthread_mutex_lock(&mtx);
        int s = my_slot(*da_dang_nhap);
        pthread_mutex_unlock(&mtx);

        if(s == -1){
            strcpy(out, "409 CONFLICT\n");
        } else {
            sprintf(out, "200 OK %d\n", s);
        }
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
    if(da_dang_nhap != -1){
        dang_online[da_dang_nhap] = 0;
        for(int i = 0; i < 20; i++){
            if(parking_status[i] == da_dang_nhap + 1){
                parking_status[i] = 0;
            }
        }
    }
    pthread_mutex_unlock(&mtx);
    while (recv(fd, line, sizeof line, MSG_DONTWAIT) > 0);
    close(fd);
    return NULL;
}


int main(int argc, char*argv[]){
	if (argc != 2) {
        fprintf(stderr, "usage: %s <port>\n", argv[0]);
        return 1;
    }
    signal(SIGPIPE, SIG_IGN);
    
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