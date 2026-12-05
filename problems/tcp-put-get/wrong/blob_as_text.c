// SAI có chủ đích: đọc theo dòng bằng fgets rồi xử lý khối dữ liệu như văn bản (strlen/strcpy): mất byte 0x00 và hiểu sai '\n'.
#include <arpa/inet.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

static char names[100][40];
static char *data[100];
static int cnt = 0;

int main(int argc, char *argv[]) {
    (void)argc;
    int ls = socket(AF_INET, SOCK_STREAM, 0);
    int yes = 1;
    setsockopt(ls, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes);
    struct sockaddr_in a = {0};
    a.sin_family = AF_INET;
    a.sin_port = htons(atoi(argv[1]));
    bind(ls, (struct sockaddr *)&a, sizeof a);
    listen(ls, 5);
    for (;;) {
        int c = accept(ls, NULL, NULL);
        FILE *f = fdopen(c, "r+");
        char line[2048];
        while (fgets(line, sizeof line, f)) {
            char nm[64];
            int len;
            if (sscanf(line, "PUT %63s %d", nm, &len) == 2) {
                char *body = calloc(len + 1, 1);
                fread(body, 1, len, f);
                int i;
                for (i = 0; i < cnt; i++)
                    if (!strcmp(names[i], nm)) break;
                if (i == cnt) strcpy(names[cnt++], nm);
                data[i] = strdup(body);  // dừng ở byte 0
                fputs("200 OK\n", f);
                fflush(f);
            } else if (sscanf(line, "GET %63s", nm) == 1) {
                int i;
                for (i = 0; i < cnt; i++)
                    if (!strcmp(names[i], nm)) break;
                if (i == cnt) {
                    fputs("404 NOT_FOUND\n", f);
                } else {
                    fprintf(f, "200 %d\n%s", (int)strlen(data[i]), data[i]);
                }
                fflush(f);
            } else if (!strncmp(line, "QUIT", 4)) {
                fputs("200 BYE\n", f);
                fflush(f);
                break;
            } else {
                fputs("400 BAD_REQUEST\n", f);
                fflush(f);
            }
        }
        fclose(f);
    }
}
