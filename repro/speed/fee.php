@@SOURCE@@
$xs = array_map('intval', file('inputs.txt'));
for ($r = 0; $r < 10; $r++) {
    $sum = 0;
    $start = hrtime(true);
    foreach ($xs as $i => $x) if (free($x)) $sum += 1 + $i % 127;
    printf("B %d %d\n", hrtime(true) - $start, $sum);
}
