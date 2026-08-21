import subprocess
import os
import time

def main():
    gcc = os.path.abspath('w64devkit/bin/gcc.exe')
    env = dict(os.environ)
    env['PATH'] = os.path.abspath('w64devkit/bin') + ';' + env.get('PATH', '')

    print("Compiling benchmarks/bench_axiom_timed.c with GCC -O3...")
    c_res = subprocess.run([gcc, '-O3', 'benchmarks/bench_axiom_timed.c', '-o', 'bench_timed.exe'], env=env, capture_output=True, text=True)
    print("Compile Exit Code:", c_res.returncode)
    print("Compile STDERR:", c_res.stderr.strip() if c_res.stderr else "<empty>")

    print("\nRunning 5 consecutive benchmark executions (10,000,000 operations each):")
    print("-" * 75)
    in_times = []
    ext_times = []

    for run_idx in range(1, 6):
        t0 = time.perf_counter()
        p = subprocess.run([os.path.abspath('bench_timed.exe')], env=env, capture_output=True, text=True)
        ext_ms = (time.perf_counter() - t0) * 1000.0
        out_line = p.stdout.strip()
        in_ms = float(out_line.split("In-Process Compute Time: ")[1].replace(" ms", ""))
        in_times.append(in_ms)
        ext_times.append(ext_ms)
        print(f"  Run #{run_idx}: {out_line} | External Wall-Clock: {ext_ms:.2f} ms")

    print("-" * 75)
    print("Summary over 5 runs:")
    print(f"  In-Process Loop Time:   avg = {sum(in_times)/5:.2f} ms | min = {min(in_times):.2f} ms | max = {max(in_times):.2f} ms")
    print(f"  Total Process Wall-Clock: avg = {sum(ext_times)/5:.2f} ms | min = {min(ext_times):.2f} ms | max = {max(ext_times):.2f} ms")

if __name__ == '__main__':
    main()
