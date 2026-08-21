# =========================================================================
# Python 3.13 Computational Benchmark
# =========================================================================
import time

def compute_heavy(iterations: int) -> int:
    acc = 0
    for i in range(iterations):
        x = (i * 3 + 7) % 1000
        y = (x * x + 13) % 997
        acc = (acc + y) % 1000000007
    return acc

def main():
    t0 = time.perf_counter()
    n = 10000000
    res = compute_heavy(n)
    dt = (time.perf_counter() - t0) * 1000.0
    print(f"Result: {res} | Time: {dt:.2f} ms")

if __name__ == "__main__":
    main()
