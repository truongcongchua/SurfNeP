#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include <arpa/inet.h>

int main(void) {
    char line[256];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = '\0';

        // 1. Chuỗi -> số 32 bit (thứ tự MẠNG)
        in_addr_t raw = inet_addr(line);
        if (raw == INADDR_NONE && strcmp(line, "255.255.255.255") != 0) {
            puts("INVALID");
            continue;
        }

        // 2. Lật về thứ tự HOST để in hex và so mặt nạ
        uint32_t h = ntohl(raw);

        // 3. Phân loại (đúng thứ tự trong đề)
        const char *kind;
        if ((h & 0xFF000000) == 0x7F000000)        kind = "LOOPBACK"; // 127.0.0.0/8
        else if ((h & 0xFF000000) == 0x0A000000 ||                    // 10.0.0.0/8
                 (h & 0xFFF00000) == 0xAC100000 ||                    // 172.16.0.0/12
                 (h & 0xFFFF0000) == 0xC0A80000)   kind = "PRIVATE";  // 192.168.0.0/16
        else if (h == 0 || h == 0xFFFFFFFF)        kind = "SPECIAL";  // 0.0.0.0, 255.255.255.255
        else                                       kind = "PUBLIC";

        // 4. Số -> chuỗi chuẩn (inet_ntoa nhận struct in_addr)
        struct in_addr a;
        a.s_addr = raw;
        printf("VALID %s 0x%08X %s\n", inet_ntoa(a), h, kind);
    }
    return 0;
}
