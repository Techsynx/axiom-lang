# Axiom v1 & v2 Implementation Progress & Verification Tracker

Single source of truth for Axiom v1 and v2 language implementation, live verification, and regression test suites.

---

## Priority Feature Matrix (v1 Core Roadmap)

| # | Feature | Status | Date Verified | Test Files (Proof) |
|---|---------|:------:|:-------------:|--------------------|
| **1** | **Variables, Primitive Types (`i64`, `f64`, `bool`, `str`), Mutability (`let mut` vs immutable `let`), Scoping & Multi-Type `print`** | **DONE** | **2026-08-21** | `tests/v1/01_variables_happy.ax`<br>`tests/v1/01_variables_edge_cases.ax`<br>`tests/v1/01_err_immutable_assign.ax`<br>`tests/v1/01_err_type_mismatch.ax`<br>`tests/v1/01_err_redeclaration.ax`<br>`tests/v1/01_err_undefined_var.ax`<br>`tests/test_v1_variables.py` |
| **2** | **Arithmetic (`+`, `-`, `*`, `/`, `%`), Comparison (`==`, `!=`, `<`, `<=`, `>`, `>=`) & Logical (`&&`, `||`, `!`) with Full Precedence & Parentheses** | **DONE** | **2026-08-21** | `tests/v1/02_operators_happy.ax`<br>`tests/v1/02_err_logical_non_bool.ax`<br>`tests/v1/02_err_relational_incompatible.ax`<br>`tests/v1/02_err_arithmetic_bool.ax`<br>`tests/v1/02_err_unary_not_int.ax`<br>`tests/test_v1_operators.py` |
| **3** | **Control Flow (`if`/`else`, `while`, `for` ranges, `break`, `continue`, boundary loops)** | **DONE** | **2026-08-21** | `tests/v1/03_control_flow_happy.ax`<br>`tests/v1/03_err_non_bool_condition.ax`<br>`tests/v1/03_err_infinite_loop.ax`<br>`tests/v1/03_err_loop_div_zero.ax`<br>`tests/test_v1_control_flow.py` |
| **4** | **Functions: Multi-Param, Return Values, Direct & Mutual Recursion, Deep Recursion (>300 frames), Strict Arity/Type Checking, Configurable Call Stack Limits** | **DONE** | **2026-08-21** | `tests/v1/04_functions_happy.ax`<br>`tests/v1/04_deep_recursion.ax`<br>`tests/v1/04_err_wrong_arg_count.ax`<br>`tests/v1/04_err_wrong_arg_type.ax`<br>`tests/v1/04_err_missing_return.ax`<br>`tests/v1/04_err_infinite_recursion.ax`<br>`tests/test_v1_functions.py` |
| **5** | **Arrays / Lists: Homogeneous Types, Index Read/Write Mutation, Dynamic Bounds Checking, Function Passing** | **DONE** | **2026-08-21** | `tests/v1/05_arrays_happy.ax`<br>`tests/v1/05_err_negative_index.ax`<br>`tests/v1/05_err_index_too_large.ax`<br>`tests/v1/05_err_mixed_type_array.ax`<br>`tests/v1/05_err_non_int_index.ax`<br>`tests/test_v1_arrays.py` |
| **6** | **Structs: Multi-Field Structs, Nested Structs, Structs with Array Fields, Array of Structs, Value Semantics, Pass/Return by Value, Compile-Time Field Checks** | **DONE** | **2026-08-21** | `tests/v1/06_structs_happy.ax`<br>`tests/v1/06_structs_arrays_combo.ax`<br>`tests/v1/06_err_nonexistent_field.ax`<br>`tests/v1/06_err_field_type_mismatch.ax`<br>`tests/test_v1_structs.py` |
| **7** | **Error Handling & Runtime Panics (Zero-Division, Deliberate Wrapping, Assertions, Specific Undefined Function Diagnostics)** | **DONE** | **2026-08-21** | `tests/v1/07_errors_happy.ax`<br>`tests/v1/07_err_undefined_fn.ax`<br>`tests/v1/07_err_assert_fail.ax`<br>`tests/v1/07_err_div_zero.ax`<br>`tests/test_v1_error_handling.py` |
| **8** | **String Formatting & Basic I/O (Concatenation, Escape Sequences, Multi-Type Variadic Prints)** | **DONE** | **2026-08-21** | `tests/v1/08_strings_happy.ax`<br>`tests/v1/08_err_string_subtraction.ax`<br>`tests/v1/08_err_string_add_int.ax`<br>`tests/test_v1_strings.py` |
| **9** | **Production CLI Toolchain (`axiom run`, `axiom check`, `axiom build`) with Clean Diagnostic Spans & Zero Tracebacks** | **DONE** | **2026-08-21** | `tests/v1/09_err_syntax.ax`<br>`tests/test_v1_cli_ux.py` |

---

## Priority Feature Matrix (v2 Modularity & Reusability Roadmap)

| # | Feature | Status | Date Verified | Test Files (Proof) |
|---|---------|:------:|:-------------:|--------------------|
| **1** | **Multi-File Modules (`import`, `module`): File Resolution, Symbol Selection, Transitive Dependencies, Deduplication, Circular Import Detection** | **DONE** | **2026-08-21** | `tests/v2/01_modules_happy.ax`<br>`tests/v2/01_double_import_happy.ax`<br>`tests/v2/01_err_circular_import.ax`<br>`tests/v2/01_err_missing_symbol.ax`<br>`tests/test_v2_modules.py` |
| 2 | Minimal Generics: Generic Functions & Structs, Monomorphization | *PENDING* | - | - |
| 3 | Minimal Standard Library: String Utilities, Math Functions | *PENDING* | - | - |
| 4 | Package / Project Structure: Manifest File (`axiom.toml`), Multi-File Directory Builds | *PENDING* | - | - |
| 5 | Editor Syntax Highlighting: VS Code TextMate Grammar | *PENDING* | - | - |

---

## Design Decisions Enforced
1. **Integer Arithmetic & Overflows**: 64-bit signed two's complement integer wrapping `(val + (1<<63)) % (1<<64) - (1<<63)` is intentionally enforced at runtime to match native ANSI C99 compilation behavior.
2. **Division by Zero**: Evaluated as a deterministic runtime panic (`RuntimeError: Division by zero error`) with exact source location line/column highlighting.
3. **Array Bounds**: Homogeneous fixed arrays with runtime bounds checking for negative and overflow indices.
4. **Recursion Safety**: VM limits call stack depth to `max_call_depth` (default 10,000 frames) and bounds total execution steps with configurable gas metering (default 10,000,000 units), preventing infinite loop and runaway recursion crashes on the host system while allowing deep legitimate recursion (e.g. `sum_to_n(300)`).
5. **Mutual Recursion**: Pre-registration of all function prototypes globally prior to type checking enables arbitrary mutual recursion and out-of-order declarations in both interpreted and C99 AOT code.
6. **Structs & Arrays Composition**: Structs support fixed array fields and arrays can contain struct elements, copied via value semantics (`memcpy` in native C99 emission).
7. **Multi-File Module Resolution**: Relative module imports (`import "path/file.ax"::{symbols};` and `import mod::{sym};`) are resolved into an AST dependency graph with recursive import resolution, symbol validation, AST deduplication, and dependency cycle detection (`ModuleError: Circular import detected`).
8. **Diagnostics UX**: Top-level exception encapsulation across all CLI entrypoints (`check`, `run`, `build`) guarantees zero unhandled Python host tracebacks across valid and adversarial inputs.

---

## Known Limitations & Deliberate Scope Boundaries
* **Standard Input (`stdin`)**: Interactive terminal input (`read_line()`, `input()`) is deliberately not supported in v1/v2 core and is deferred to post-v2 standard I/O library. Standard output via `print(...)` is fully supported with variadic arguments, escape sequences, and multi-type formatting.
* **Heap Dynamic Allocation / Resizable Vectors**: v1/v2 focuses on fixed-length arrays `[T; N]`. Dynamic resizing vectors are scheduled for post-v2 standard library.
* **Interpreted Max Call Depth**: The VM defaults to `max_call_depth = 10,000` call frames (configurable via constructor) with `sys.setrecursionlimit` scaled automatically. Native C99 binaries have no interpreter call depth cap.
* **Unicode Identifiers**: Variable, struct, and function identifiers require ASCII alphanumeric and underscores `[a-zA-Z0-9_]`. String literals support full Unicode characters and escape sequences (`\n`, `\t`, `\r`, `\"`, `\\`).

---

## Regression Test Suite Log
* Total Automated Tests: **63 passing** (`pytest tests/ -v`)
* Full Regression Duration: **8.02s**
* Zero Unhandled Python Tracebacks Across All Test Files: **Verified (0 tracebacks)**
