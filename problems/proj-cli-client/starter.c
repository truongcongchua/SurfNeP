// Client dòng lệnh: ./cli <địa chỉ IPv4> <cổng>
// Luồng chính: fgets(stdin) -> "LỆNH|id|tham số..." (thoát %,|), tối đa 16 yêu cầu chờ (mutex + cond).
// Luồng nhận: recv -> tách dòng -> RES (khớp id, khối 101 + n ROW), PUSH (in ngay), in theo định dạng trong đề.
#include <arpa/inet.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

int main(int argc, char *argv[]) {
    if (argc != 3) return 1;
    // TODO
    return 0;
}
