#include <stdio.h>
#include <time.h>
@@HEADER@@
@@SOURCE@@

static long long now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (long long)t.tv_sec * 1000000000 + t.tv_nsec;
}

int main(void) {
    int xs[4096];
    FILE *f = fopen("inputs.txt", "r");
    if (!f) return 1;
    for (int i = 0; i < 4096; i++) if (fscanf(f, "%d", &xs[i]) != 1) return 2;
    fclose(f);
    @@INIT@@
    for (int r = 0; r < 10; r++) {
        int sum = 0;
        long long start = now();
        for (int i = 0; i < 4096; i++) if (@@CALL@@) sum += 1 + (i % 127);
        long long elapsed = now() - start;
        printf("B %lld %d\n", elapsed, sum);
    }
}
