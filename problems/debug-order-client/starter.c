#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>

static char buf[8192];
static int buflen = 0;

static int read_line(int sock, char *line) {
    for (;;) {
        char *nl = memchr(buf, '\n', buflen);
        if (nl) {
            int n = (int)(nl - buf);
            memcpy(line, buf, n);
            line[n] = 0;
            buflen = 0;
            return 1;
        }
        if (buflen == sizeof(buf)) return 0;
        int k = recv(sock, buf + buflen, sizeof(buf) - buflen, 0);
        if (k <= 0) return 0;
        buflen += k;
    }
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <server_ip> <port>\n", argv[0]);
        return 1;
    }
    int client_socket = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    struct sockaddr_in server_addr;
    server_addr.sin_family = AF_INET;
    server_addr.sin_port = htons(atoi(argv[2]));
    server_addr.sin_addr.s_addr = inet_addr(argv[1]);
    if (connect(client_socket, (struct sockaddr *)&server_addr, sizeof(server_addr)) == -1) {
        perror("connect");
        close(client_socket);
        exit(EXIT_FAILURE);
    }

    char line[8192], input[8192];
    if (!read_line(client_socket, line)) {
        close(client_socket);
        return 0;
    }
    puts(line);
    fflush(stdout);

    while (fgets(input, sizeof(input), stdin)) {
        size_t n = strlen(input);
        send(client_socket, input, n, 0);
        int is_list = strncmp(input, "LIST", 4) == 0;
        int is_quit = strcmp(input, "QUIT\n") == 0;

        if (!read_line(client_socket, line)) break;
        printf(line);
        printf("\n");
        int server_gone = 0;
        if (is_list && strncmp(line, "200", 3) == 0) {
            server_gone = 1;
            while (read_line(client_socket, line)) {
                puts(line);
                if (strcmp(line, "END") == 0) {
                    server_gone = 0;
                    break;
                }
            }
        }
        fflush(stdout);
        if (is_quit || server_gone) break;
    }
    close(client_socket);
    return 0;
}
