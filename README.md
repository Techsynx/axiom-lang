# Axiom Programming Language

> **Status**: Experimental / Educational Project (Not Production Ready)  
> **Regression Test Suite**: [![Tests](https://img.shields.io/badge/tests-63%20passed-brightgreen.svg)]() 63/63 tests passing

**Axiom** is a small, experimental statically-typed programming language built from scratch in Python to explore and learn compiler engineering. It features a hand-written recursive-descent lexer and Pratt parser, a strict type checker, a deterministic virtual machine interpreter with gas metering, and an Ahead-Of-Time (AOT) C99 transpilation backend that compiles directly to native standalone machine binaries via GCC or Clang.

---

## Quickstart

### Prerequisites
* Python 3.10+
* Optional: GCC or Clang (for compiling native C99 binaries)
* Python packages (for running test suites):
  ```bash
  pip install pytest z3-solver numpy
  ```

### Minimal Example (`hello.ax`)
```axiom
// hello.ax — A minimal Axiom program

fn fibonacci(n: i64) -> i64 {
    if n <= 0 { return 0; }
    if n == 1 { return 1; }
    return fibonacci(n - 1) + fibonacci(n - 2);
}

fn main() -> i64 {
    let count: i64 = 10;
    let result: i64 = fibonacci(count);
    print("Fibonacci of", count, "is:", result);
    return result;
}
```

### CLI Usage

```bash
# 1. Typecheck the source file
python axiom.py check hello.ax

# 2. Run the program directly on the Axiom deterministic VM
python axiom.py run hello.ax

# 3. Transpile to native C99 and compile with GCC -O3
python axiom.py build hello.ax -o hello.c
gcc -O3 hello.c -o hello.exe
./hello.exe
```

---

## Implemented & Verified Features (v1 & v2 Roadmap)

The following features are fully implemented, verified with live compiler tests, and permanently enforced by the automated regression suite:

1. **Variables & Primitive Types**:
   * Primitives: `i64`, `f64`, `bool`, `str`.
   * Mutability checking: `let mut` for mutable variables, `let` for immutable variables (reassignment to immutable variables is rejected at check time).
   * Lexical block scoping and shadowing rules.

2. **Operators & Precedence**:
   * Full Pratt parser precedence hierarchy.
   * Arithmetic operators: `+`, `-`, `*`, `/`, `%`.
   * Comparison operators: `==`, `!=`, `<`, `<=`, `>`, `>=`.
   * Logical operators: `&&`, `||`, `!` (strictly boolean-typed).
   * Bitwise and shift operators: `&`, `|`, `^`, `<<`, `>>`.

3. **Control Flow**:
   * Conditional branches: `if` / `else` (expressions and statements).
   * Loops: `while` loops, `for` range loops (`for i in 0..N`).
   * Loop control: `break` and `continue` statements.
   * Gas metering on the VM to prevent runaway infinite loops.

4. **Functions & Recursion**:
   * Multi-parameter functions with explicit return types.
   * Direct recursion and global mutual recursion (`is_even` <-> `is_odd`).
   * Deep recursion support (e.g. `sum_to_n(300)`).
   * Strict arity checking, argument type checking, and return statement validation on non-void functions.

5. **Arrays / Fixed-Size Lists**:
   * Homogeneous array types: `[T; N]` (e.g. `[i64; 5]`).
   * 0-based indexing for reads (`arr[i]`) and in-place element mutation (`arr[i] = val`).
   * Runtime dynamic bounds checking (negative indices and overflow indices produce clean error diagnostics).
   * Arrays passed to and returned from functions.

6. **Structs & Value Semantics**:
   * User-defined multi-field structs (`struct Point { x: i64, y: i64 }`).
   * Nested structs (`struct Circle { center: Point, radius: i64 }`).
   * Structs containing fixed array fields and arrays containing struct elements.
   * Strict value semantics: pass-by-value and return-by-value.
   * Compile-time field existence and field type verification.

7. **Error Handling & Invariants**:
   * Deliberate 64-bit signed two's complement integer wrapping matching ANSI C99 native semantics.
   * Division-by-zero handled as a runtime panic (`RuntimeError`) with source location highlighting.
   * Built-in `assert(condition, "message")` runtime validation.
   * Precise diagnostic spans with file, line, and column markers for syntax and type errors.

8. **String Formatting & Basic I/O**:
   * String concatenation with `str + str`.
   * Full escape sequences: `\n`, `\t`, `\r`, `\"`, `\\`.
   * Variadic multi-type `print(...)` supporting `str`, `i64`, `f64`, and `bool`.

9. **Multi-File Modules (`import`, `module`)**:
   * File-based imports: `import "modules/math_utils.ax"::{add, multiply};` and component imports `import utils::helpers::{format_num};`.
   * Selective symbol importing and wildcard imports (`::*`).
   * Transitive dependency resolution and AST deduplication.
   * Circular dependency cycle detection (`ModuleError: Circular import detected`).

---

## Known Limitations

The following items are deliberately descoped or simplified in the current core version:

* **Standard Input (`stdin`)**: Interactive terminal input (`read_line()`, `input()`) is not supported in the core language and is planned for standard I/O library additions. Standard output via `print(...)` is fully supported.
* **Heap Dynamic Allocation / Resizable Vectors**: The language currently focuses on fixed-length stack/value arrays `[T; N]`. Dynamic resizing heap vectors are scheduled for post-v2.
* **Interpreted Max Call Depth**: The VM defaults to `max_call_depth = 10,000` call frames (configurable in the interpreter) with `sys.setrecursionlimit` scaled automatically. Native C99 binaries have no interpreter call depth limit.
* **Unicode Identifiers**: Variable, struct, and function identifiers require ASCII alphanumeric characters and underscores (`[a-zA-Z0-9_]`). String literals support full Unicode characters and escape sequences.

---

## Exploratory / Future Ideas (Not Implemented in Core)

The repository contains experimental research prototypes exploring advanced language concepts. These are not part of the stable verified core:
* Compile-time tensor shape invariance (`Tensor<f32, [B, 128]>`) and matrix multiplication operator `@`.
* Source-to-source symbolic automatic differentiation (`grad(f)`).
* Zero-Knowledge constraint synthesis (`circuit` declarations exporting to R1CS json).
* Capability-gated algebraic effects (`effect`, `with...handle`).
* SMT refinement type verification contracts (`requires`, `ensures`).

---

## Running the Automated Test Suite

Axiom includes an end-to-end regression test suite testing both the Python VM and native C99 GCC compilation:

```bash
python -m pytest tests/ -v
```

**Current Test Status**: 63 / 63 tests passing (100% pass rate).

---

## License

This project is open-source software licensed under the [MIT License](LICENSE).
