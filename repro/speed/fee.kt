@@SOURCE@@
fun main() {
    val xs = java.io.File("inputs.txt").readLines().map { it.toInt() }.toIntArray()
    repeat(10) {
        var total = 0
        val start = System.nanoTime()
        for (i in xs.indices) if (free(xs[i])) total += 1 + i % 127
        println("B " + (System.nanoTime() - start) + " " + total)
    }
}
