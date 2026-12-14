#include<stdio.h>
#include<string.h>
#include<stdlib.h>
#include<ctype.h>
#include <signal.h>       // signal
#include <unistd.h>       // close
#include <sys/socket.h>   // socket, bind, listen, accept, send, recv
#include <arpa/inet.h>    // sockaddr_in, htons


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

int main(int argc, char *argv[]){
    if(argc != 3){
        fprintf(stderr, "usage: %s <ip> <port>\n", argv[0]);
        return 1;
    }
    signal(SIGPIPE, SIG_IGN);
    //socket
    int sock = socket(AF_INET, SOCK_STREAM, 0);
    if(sock < 0){
        perror("socket");
        exit(EXIT_FAILURE);
    }
    //connect
    struct sockaddr_in addr = {0};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(atoi(argv[2]));
    addr.sin_addr.s_addr = inet_addr(argv[1]);
    if(connect(sock, (struct sockaddr*) &addr, sizeof addr) < 0){
        perror("connect");
        return 1;
    }
    char chao[1024];


    if (doc_dong(sock, chao, sizeof chao) == 0) {
        close(sock);
        return 0;
    }
    printf("%s\n", chao);
    fflush(stdout);
    if (strncmp(chao, "200", 3) != 0) {
        close(sock);
        return 0;
    }


    while(1){
        char lenh[2048];
        if(fgets(lenh, sizeof lenh, stdin) == NULL){
            break;
        }
        lenh[strcspn(lenh, "\n")] = '\0';
        gui(sock, lenh);
        gui(sock, "\n");
        char dong[1024];
        if (doc_dong(sock, dong, sizeof dong) == 0) {
            break;                          // server đóng kết nối → thoát vòng while
        }
        printf("%s\n", dong);
        fflush(stdout);
        if (strcmp(lenh, "LIST") == 0 && strncmp(dong, "200", 3) == 0) {
            while (1) {
                if (doc_dong(sock, dong, sizeof dong) == 0) {
                    close(sock);            // server đóng giữa chừng
                    return 0;
                }
                printf("%s\n", dong);
                fflush(stdout);
                if (strcmp(dong, "END") == 0) {
                    break; 
                }                
            }
        }
        if (strcmp(lenh, "QUIT") == 0) {
            break;                          // đã in phản hồi của QUIT rồi → thoát
        }
    }
    close(sock);
    return 0;
}