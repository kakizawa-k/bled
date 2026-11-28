@@SOURCE@@
(def xs (mapv #(Long/parseLong %) (clojure.string/split-lines (slurp "inputs.txt"))))
(dotimes [_ 10]
  (let [start (System/nanoTime)
        sum (reduce-kv (fn [acc i x] (if (free x) (+ acc 1 (mod i 127)) acc)) 0 xs)]
    (println "B" (- (System/nanoTime) start) sum)))
