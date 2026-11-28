import java.nio.file.*;
@@SOURCE@@
class Main {
    public static void main(String[] args) throws Exception {
        var xs = Files.lines(Path.of("inputs.txt")).mapToInt(Integer::parseInt).toArray();
        var fee = new Fee();
        for (int r=0; r<10; r++) {
            int sum=0;
            long start=System.nanoTime();
            for (int i=0; i<xs.length; i++) if (fee.free(xs[i])) sum += 1+i%127;
            System.out.println("B " + (System.nanoTime()-start) + " " + sum);
        }
    }
}
