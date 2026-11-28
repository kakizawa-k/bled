extends SceneTree
@@SOURCE@@
func _init():
    var text = FileAccess.get_file_as_string("inputs.txt")
    var xs = PackedInt32Array()
    for s in text.split("\n", false):
        xs.append(int(s))
    for r in range(10):
        var total = 0
        var start = Time.get_ticks_usec()
        for i in range(xs.size()):
            if free_fee(xs[i]):
                total += 1 + i % 127
        print("B %d %d" % [(Time.get_ticks_usec()-start)*1000,total])
    quit()
