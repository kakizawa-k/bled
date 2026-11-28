use Time::HiRes qw(clock_gettime CLOCK_MONOTONIC);
open(my $f, '<', 'inputs.txt') or die $!;
my @xs = map { int($_) } <$f>;
for (1..10) {
    my $sum = 0;
    my $start = clock_gettime(CLOCK_MONOTONIC);
    for my $i (0..$#xs) {
        my $amount = $xs[$i];
        @@SOURCE@@
        $sum += 1 + $i%127 if $free;
    }
    printf "B %.0f %d\n", (clock_gettime(CLOCK_MONOTONIC)-$start)*1e9,$sum;
}
