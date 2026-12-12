#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define HOUR 3600L

static int class_rank(const char *cls) {
    if (strcmp(cls, "ECONOMY") == 0) return 0;
    if (strcmp(cls, "BUSINESS") == 0) return 1;
    return -1;
}

static int valid_status(const char *s) {
    return strcmp(s, "SCHEDULED") == 0 || strcmp(s, "DELAYED") == 0 || strcmp(s, "CANCELLED") == 0 || strcmp(s, "RESCHEDULED") == 0;
}

// Hãng đổi/hủy chuyến (business-rules mục 5): hủy, đổi lịch, hoặc trễ từ 3 giờ trở lên.
static int airline_event(const char *status, long delay) {
    return strcmp(status, "CANCELLED") == 0 || strcmp(status, "RESCHEDULED") == 0 || (strcmp(status, "DELAYED") == 0 && delay >= 3 * HOUR);
}

static void cancel_quote(const char *cls, long price, long secs, const char *status, long delay, const char *state) {
    if (strcmp(state, "ISSUED") != 0) {
        puts("ERR 245");
        return;
    }
    int rank = class_rank(cls);
    if (airline_event(status, delay)) {
        if (secs <= 0) puts("ERR 241");
        else printf("OK 0 %ld\n", price);   // hoàn 100%, không phí
        return;
    }
    if (secs < 3 * HOUR || (rank == 0 && secs < 24 * HOUR)) {
        puts("ERR 241");
        return;
    }
    long fee = rank == 0 ? 500000 : 300000;
    long refund = price - fee > 0 ? price - fee : 0;
    printf("OK %ld %ld\n", fee, refund);
}

static void change_quote(const char *cls, long price, long secs, const char *status, long delay, const char *state, int same_route, const char *new_cls,
                         long new_price) {
    if (strcmp(state, "ISSUED") != 0) {
        puts("ERR 245");
        return;
    }
    int event = airline_event(status, delay);
    if ((event && secs <= 0) || (!event && secs < 3 * HOUR)) {
        puts("ERR 242");
        return;
    }
    if (!same_route) {
        puts("ERR 243");
        return;
    }
    if (class_rank(new_cls) < class_rank(cls)) {
        puts("ERR 244");
        return;
    }
    if (event && class_rank(new_cls) == class_rank(cls)) {
        puts("OK 0 0 0");   // hãng đổi: đổi miễn phí, không thu chênh lệch (cùng hạng)
        return;
    }
    long fee = event ? 0 : (class_rank(cls) == 0 ? 350000 : 0);
    long diff = new_price > price ? new_price - price : 0;
    printf("OK %ld %ld %ld\n", fee, diff, fee + diff);
}

int main(void) {
    char line[512];
    while (fgets(line, sizeof(line), stdin) != NULL) {
        char command[16], cls[16], status[16], state[24], extra[16], new_cls[16];
        long price, secs, delay, new_price;
        int same;
        int n = sscanf(line, "%15s", command);
        if (n != 1) {
            puts("ERR 200");
            continue;
        }
        if (strcmp(command, "CANCEL") == 0) {
            n = sscanf(line, "%*s %15s %ld %ld %15s %ld %23s %15s", cls, &price, &secs, status, &delay, state, extra);
            if (n != 6 || class_rank(cls) < 0 || price < 0 || !valid_status(status) || delay < 0) puts("ERR 200");
            else cancel_quote(cls, price, secs, status, delay, state);
        }
        else if (strcmp(command, "CHANGE") == 0) {
            n = sscanf(line, "%*s %15s %ld %ld %15s %ld %23s %d %15s %ld %15s", cls, &price, &secs, status, &delay, state, &same, new_cls, &new_price, extra);
            if (n != 9 || class_rank(cls) < 0 || class_rank(new_cls) < 0 || price < 0 || new_price < 0 || !valid_status(status) || delay < 0 || (same != 0 && same != 1))
                puts("ERR 200");
            else change_quote(cls, price, secs, status, delay, state, same, new_cls, new_price);
        }
        else {
            puts("ERR 200");
        }
    }
    return 0;
}
