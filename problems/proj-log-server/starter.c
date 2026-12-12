// Server của bài proj-hello-server + ghi log: ./server <cổng> <max_clients> <hold_seconds> <log_file>
// Chép bài proj-hello-server (cả codec và framer) làm nền, rồi thêm: log_init (fopen "a"), log_info, log_message (che bằng log_redact),
// gọi log_message cho từng RECV (trước codec_split) và từng SEND, log_info cho CONNECT/CLOSE.
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

int main(int argc, char *argv[]) {
    if (argc < 5) {
        fprintf(stderr, "Usage: %s <port> <max_clients> <hold_seconds> <log_file>\n", argv[0]);
        return 1;
    }
    // TODO
    return 0;
}
