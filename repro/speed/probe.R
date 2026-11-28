@@SOURCE@@
xs <- scan("inputs.txt", integer(), quiet=TRUE)
weights <- 1L + (seq_along(xs)-1L) %% 127L
for (r in 1:10) {
    # Batch repeated passes to exceed proc.time's millisecond resolution.
    start <- proc.time()[["elapsed"]]
    total <- 0L
    for (j in 1:1000) total <- total + sum(weights[free(xs)])
    elapsed <- proc.time()[["elapsed"]] - start
    cat(sprintf("B %.0f %.0f\n",elapsed*1e9/1000,total/1000))
}
