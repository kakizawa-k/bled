import 'dart:io';
@@SOURCE@@
void main() {
  final xs = File('inputs.txt').readAsLinesSync().map(int.parse).toList();
  for (var r = 0; r < 10; r++) {
    var sum = 0;
    final time = Stopwatch()..start();
    for (var i = 0; i < xs.length; i++) {
      if (free(xs[i])) sum += 1 + i % 127;
    }
    time.stop();
    print('B ${time.elapsedTicks * 1000000000 ~/ time.frequency} $sum');
  }
}
