@@SOURCE@@
const xs = require('node:fs').readFileSync('inputs.txt', 'utf8').trim().split(/\s+/).map(Number);
for (let r = 0; r < 10; ++r) {
    let sum = 0;
    const start = process.hrtime.bigint();
    for (let i = 0; i < xs.length; ++i) if (free(xs[i])) sum += 1 + i % 127;
    console.log('B', String(process.hrtime.bigint() - start), sum);
}
