/* The calculation resides in the object compiled from invoice.blib by Bled. */
#include "bled.h"
#include <stdio.h>
#include <inttypes.h>
#include <errno.h>
#include <stdlib.h>
static int parse(const char *s, uint32_t *dst) {
    char *end = NULL;
    if (*s<'0' || *s>'9') return 0;
    errno = 0;
    unsigned long long v = strtoull(s, &end, 10);
    if (errno || *end || v > UINT32_MAX) return 0;
    *dst = (uint32_t)v;
    return 1;
}
int main(int argc, char **argv) {
    uint32_t frame[bled_words_xinvoice] = {1000};
    if (argc != 4 || !parse(argv[1], frame+2) || !parse(argv[2], frame+3) || !parse(argv[3], frame+4)) {
        fprintf(stderr, "Usage: invoice PRICE QUANTITY PERCENT\n");
        return 2;
    }
    uint32_t stop = bled_u32_xinvoice(frame, bled_words_xinvoice);
    if (stop) return (int)stop;
    printf("%" PRIu32 " %" PRIu32 " %" PRIu32 "\n", frame[10], frame[11], frame[12]);
    return 0;
}
