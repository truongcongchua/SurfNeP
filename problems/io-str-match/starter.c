#include <stdio.h>
#include <string.h>

static const char *T[] = {"apple", "banana", "grape", "apple pie", "pineapple", "cherry"};
#define NT 6

int main(void) {
    char line[512];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        // TODO: QUIT, LIST (so cả dòng); GET, FIND, EXT, HOST (so tiền tố có dấu cách); còn lại UNKNOWN
        puts("UNKNOWN");
    }
    (void)T;
    return 0;
}
