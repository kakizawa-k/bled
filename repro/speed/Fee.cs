using System;
using System.IO;
using System.Diagnostics;
using System.Reflection;
@@SOURCE@@
class Probe {
    static void Main() {
        var xs = Array.ConvertAll(File.ReadAllLines("inputs.txt"), int.Parse);
        var method = typeof(Fee).GetMethod("Free", BindingFlags.NonPublic | BindingFlags.Instance);
        var free = (Func<int,bool>)Delegate.CreateDelegate(typeof(Func<int,bool>), new Fee(), method);
        for (int r=0; r<10; r++) {
            int sum=0;
            long start = Stopwatch.GetTimestamp();
            for (int i=0; i<xs.Length; i++) if (free(xs[i])) sum += 1 + i%127;
            long ns = (Stopwatch.GetTimestamp()-start)*1000000000 / Stopwatch.Frequency;
            Console.WriteLine("B {0} {1}", ns, sum);
        }
    }
}
