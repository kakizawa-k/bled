@@SOURCE@@
val xs = scala.io.Source.fromFile("inputs.txt").getLines.map(_.toInt).toArray
for (_ <- 0 until 10) {
  var sum = 0
  val start = System.nanoTime()
  var i = 0
  while (i < xs.length) {
    if (Fee.free(xs(i))) sum += 1 + i % 127
    i += 1
  }
  println("B " + (System.nanoTime() - start) + " " + sum)
}
