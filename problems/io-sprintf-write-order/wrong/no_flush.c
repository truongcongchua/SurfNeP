// SAI có chủ đích: trộn write(1) và fprintf(stdout) mà không fflush: khi stdout là tệp, mọi dòng F bị dồn xuống cuối.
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
            int n = sprintf(buf, "[%d] %s\n", seq, text);
            if (write(1, buf, (size_t)n) != n) return 1;
            wbytes += n;
        } else if (line[0] == 'F') {
            fbytes += fprintf(stdout, "[%d] %s\n", seq, text);
        }
    }
    fprintf(stdout, "W=%ld F=%ld\n", wbytes, fbytes);
    return 0;
}
