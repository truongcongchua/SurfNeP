#define _GNU_SOURCE            // phải đứng trên mọi #include
/* C chuẩn */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>           // strcasecmp, bzero
#include <stdint.h>            // uint16_t, uint32_t
#include <stdbool.h>
#include <stdarg.h>
#include <ctype.h>
#include <limits.h>
#include <errno.h>
#include <time.h>
/* Hệ thống */
#include <unistd.h>            // read, write, close, fork
#include <fcntl.h>             // fcntl, O_NONBLOCK
#include <signal.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <sys/wait.h>          // waitpid
#include <sys/time.h>          // struct timeval
#include <sys/select.h>
#include <sys/ioctl.h>
#include <poll.h>
#include <pthread.h>
/* Mạng */
#include <sys/socket.h>
#include <netinet/in.h>        // sockaddr_in, htons
#include <arpa/inet.h>         // inet_pton, inet_ntop
#include <netdb.h>             // getaddrinfo

int main(int argc, char* argv[]){
    char line[256];
    while(fgets(line, sizeof line, stdin)){
        line[strcspn(line, "\r\n")] = '\0';
        char type[8];
        char num[64];
        char extra[8];
        int k = sscanf(line, "%7s %63s %7s", type, num, extra);
        if(k == 0 || k == EOF) continue;
        if(k != 2){
            printf("ERROR\n");
            continue;
        }
        if(strcmp(type, "u16") != 0 && strcmp(type, "u32") != 0){
            printf("ERROR\n");
            continue;
        }
        int numok = 1; 
        unsigned long long v = 0;
        for(int i = 0; num[i] != '\0'; i++){
            if(num[i] < '0' || num[i] > '9'){
                numok = 0;
                break;
            } else if(v <= 0xFFFFFFFFULL){
                v = v*10 + (num[i] - '0'); 
            }
        }
        if(!numok){ printf("ERROR\n"); continue; }
        int is16 = strcmp(type, "u16");
        if(is16 == 0 && v > 0xFFFF){
            printf("ERROR\n");
            continue;
        }else if (v > 0XFFFFFFFFULL){
            printf("ERROR\n");
            continue;
        }
        if (is16 == 0) {
            uint16_t net = htons((uint16_t)v);
            unsigned char b[2];
            memcpy(b, &net, 2);
            for (int i = 0; i < 2; i++) {
                if (i > 0) printf(" ");
                printf("%02X", b[i]);
            }
            printf(" | %u\n", (unsigned)net);
        } else {
            uint32_t net = htonl((uint32_t)v);
            unsigned char b[4];
            memcpy(b, &net, 4);
            for (int i = 0; i < 4; i++) {
                if (i > 0) printf(" ");
                printf("%02X", b[i]);
            }
            printf(" | %u\n", net);
        }
    }
    return 0;
}