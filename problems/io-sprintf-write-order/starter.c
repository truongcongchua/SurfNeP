#include <stdio.h>
#include <string.h>
#include <unistd.h>

int main(void) {
    char line[512];
    int seq = 0;
    long wbytes = 0, fbytes = 0;
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        seq++;
        const char *text = line[0] && line[1] == ' ' ? line + 2 : "";
        char buf[64];
        if (line[0] == 'W') {
            // TODO: n = sprintf(buf, "[%d] %s\n", seq, text); fflush(stdout) (tại sao?); write(1, buf, n); wbytes += n
            (void)buf; (void)text;
        } else if (line[0] == 'F') {
            // TODO: n = fprintf(stdout, "[%d] %s\n", seq, text); fbytes += n
        }
    }
    // TODO: fprintf(stdout, "W=%ld F=%ld\n", wbytes, fbytes)
    (void)wbytes; (void)fbytes;
    return 0;
}
