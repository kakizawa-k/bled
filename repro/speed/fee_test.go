package fee

import (
    "fmt"
    "os"
    "testing"
    "time"
)

func TestBench(t *testing.T) {
    f, err := os.Open("inputs.txt")
    if err != nil { t.Fatal(err) }
    defer f.Close()
    var xs [4096]int
    for i := range xs {
        if _, err := fmt.Fscan(f, &xs[i]); err != nil { t.Fatal(err) }
    }
    for r := 0; r < 10; r++ {
        sum := 0
        start := time.Now()
        for i, x := range xs {
            if free(x) { sum += 1 + i%127 }
        }
        fmt.Println("B", time.Since(start).Nanoseconds(), sum)
    }
}
