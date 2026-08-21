// =========================================================================
// Node.js (V8 JIT) Computational Benchmark
// =========================================================================
function computeHeavy(iterations) {
    let acc = 0;
    for (let i = 0; i < iterations; i++) {
        let x = (i * 3 + 7) % 1000;
        let y = (x * x + 13) % 997;
        acc = (acc + y) % 1000000007;
    }
    return acc;
}

function main() {
    const start = performance.now();
    const n = 10000000;
    const res = computeHeavy(n);
    const end = performance.now();
    console.log(`Result: ${res} | Time: ${(end - start).toFixed(2)} ms`);
}

main();
