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
    if(argc != 2){
        printf("Usage: %s<port>\n", argv[0]);
        return 1;
    }
    //socket
    int listener = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if(listener < 0){
        perror("socket");
        exit(EXIT_FAILURE);
    }
    //bind
    struct sockaddr_in addr;
    addr.sin_family = AF_INET;
    addr.sin_port = htons(atoi(argv[1]));
    addr.sin_addr.s_addr = INADDR_ANY;
    if(bind(listener, (struct sockaddr*)&addr, sizeof addr) == -1){
        perror("bind");
        close(listener);
        exit(EXIT_FAILURE);
    }
    //listen
    if(listen(listener, 5) == -1){
        perror("listen");
        close(listener);
        exit(EXIT_FAILURE);
    }
    while(1){
        int client = accept(listener, NULL, NULL);
        if(client == -1){
            perror("accept");
            close(listener);
            exit(EXIT_FAILURE);
        }
        char buffer[1024];
        int message_received = recv(client, buffer, sizeof(buffer), 0);
        if(message_received  == -1){
            perror("receive");
            close(client);
        }
        int n;
        while ((n = recv(client, buffer, sizeof(buffer), 0)) > 0) {
            send(client, buffer, n, 0);
        }       
        close(client);
    }
    close(listener);
    return 0;
}