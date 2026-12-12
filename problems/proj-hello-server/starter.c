// Khung server của project: ./server <cổng> [max_clients] [hold_seconds]
// Gợi ý cấu trúc (giống project): main -> accept -> một luồng mỗi client -> recv -> framer -> codec_split -> dispatch.
// Chép lại codec_* (bài proj-codec) và framer_* (bài proj-framer) của bạn vào đây; cả file là một bài nộp.
#include <arpa/inet.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

int main(int argc, char *argv[]) {
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <port> [max_clients] [hold_seconds]\n", argv[0]);
        return 1;
    }
    // TODO: socket, bind, listen, vòng accept; giữ tối đa max_clients kết nối; mỗi kết nối một luồng (pthread_create + pthread_detach)
    return 0;
}
