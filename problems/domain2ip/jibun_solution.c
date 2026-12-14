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
#include <netdb.h>           

int main(int argc, char *argv[]){
    char line[512];
    while(fgets(line, sizeof line, stdin)){
        line[strcspn(line, "\r\n")] = '\0';
        if(line[0] == '\0') continue;
        struct addrinfo hints, *res;
        memset(&hints, 0, sizeof hints);
        hints.ai_family = AF_INET;
        hints. ai_socktype = SOCK_STREAM;
        if(getaddrinfo(line, NULL, &hints, &res) != 0){
            printf("%s: NOT_FOUND\n", line);
            continue;
        }
        printf("%s:", line);
        for(struct addrinfo *p = res; p != NULL; p = p->ai_next){
            struct sockaddr_in *a = (struct sockaddr_in *)p->ai_addr;
            printf(" %s", inet_ntoa(a->sin_addr));
        }
        printf("\n");
        freeaddrinfo(res);
    }
    return 0;
}