#ifndef BINDB_H
#define BINDB_H

typedef struct {
    int id;
    char name[24];
    double balance;
    int deleted;
} Row;

#endif
