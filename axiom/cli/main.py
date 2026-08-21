"""
Axiom CLI Driver: Complete command-line toolchain for building, checking, proving, and running Axiom code.
"""

import sys
import os
import argparse
import json
import time
from typing import Optional

from ..compiler.frontend.parser import parse_source, ParserError
from ..compiler.frontend.lexer import LexerError
from ..compiler.frontend.module_loader import ModuleLoader, ModuleError
from ..compiler.semantics.checker import TypeChecker, TypeError
from ..compiler.semantics.solver import SMTVerificationError
from ..compiler.semantics.borrow import OwnershipError
from ..compiler.backend.interpreter import AxiomInterpreter, RuntimeError as AxiomRuntimeError
from ..compiler.backend.c_llvm import CCodeGen
from ..compiler.ir.zk_circuit import ZKCircuitCompiler
from ..compiler.ir.autodiff import AutoDiffEngine


try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


def cmd_check(args):
    """Typecheck and formally verify an Axiom source file."""
    file_path = args.file
    if not os.path.exists(file_path):
        print(f"error: File '{file_path}' not found.")
        sys.exit(1)

    with open(file_path, "r", encoding="utf-8") as f:
        source = f.read()

    print(f"[Axiom] Checking {file_path}...")
    t0 = time.perf_counter()

    try:
        program = parse_source(source, file_path)
        program = ModuleLoader().resolve_program(program, file_path)
        checker = TypeChecker(enable_smt_proofs=True)
        checker.check_program(program)
        dt = (time.perf_counter() - t0) * 1000
        print(f"[SUCCESS] All type checks, linear resource rules, and SMT formal proofs PASSED in {dt:.2f}ms.")
    except (LexerError, ParserError, TypeError, OwnershipError, ModuleError) as e:
        print(e.span.format_diagnostic(source, e.message, "error"))
        sys.exit(1)
    except SMTVerificationError as e:
        print(e.span.format_diagnostic(source, e.format_details(), "proof_failure"))
        sys.exit(1)


def cmd_prove(args):
    """Execute deep SMT formal verification on all contracts and invariants."""
    cmd_check(args)


def cmd_run(args):
    """Typecheck, verify, and run an Axiom source file in the deterministic VM."""
    file_path = args.file
    if not os.path.exists(file_path):
        print(f"error: File '{file_path}' not found.")
        sys.exit(1)

    with open(file_path, "r", encoding="utf-8") as f:
        source = f.read()

    try:
        program = parse_source(source, file_path)
        program = ModuleLoader().resolve_program(program, file_path)
        checker = TypeChecker(enable_smt_proofs=not args.no_prove)
        checker.check_program(program)

        interpreter = AxiomInterpreter(gas_limit=args.gas_limit)
        interpreter.load_program(program)

        print(f"\033[1;36m[Axiom VM]\033[0m Executing 'main' (Gas Limit: {args.gas_limit:,})...\n" + "-"*50)
        t0 = time.perf_counter()
        res = interpreter.run_function("main", [])
        dt = (time.perf_counter() - t0) * 1000
        print("-" * 50)
        print(f"[SUCCESS] Result: {res} | Gas Consumed: {interpreter.gas_used:,} units | Time: {dt:.2f}ms")

    except (LexerError, ParserError, TypeError, OwnershipError, ModuleError) as e:
        print(e.span.format_diagnostic(source, e.message, "error"))
        sys.exit(1)
    except SMTVerificationError as e:
        print(e.span.format_diagnostic(source, e.format_details(), "proof_failure"))
        sys.exit(1)
    except AxiomRuntimeError as e:
        if e.span:
            print(e.span.format_diagnostic(source, f"Runtime error: {e.message}", "error"))
        else:
            print(f"[Runtime Error]: {e.message}")
        sys.exit(1)
    except RecursionError:
        print("[Runtime Error]: Maximum recursion depth exceeded (stack overflow)")
        sys.exit(1)


def cmd_build(args):
    """Transpile Axiom code to high-performance C99 / LLVM-ready native code."""
    file_path = args.file
    out_path = args.out or file_path.replace(".ax", ".c")

    if not os.path.exists(file_path):
        print(f"error: File '{file_path}' not found.")
        sys.exit(1)

    with open(file_path, "r", encoding="utf-8") as f:
        source = f.read()

    try:
        program = parse_source(source, file_path)
        program = ModuleLoader().resolve_program(program, file_path)
        checker = TypeChecker(enable_smt_proofs=True)
        checker.check_program(program)

        codegen = CCodeGen()
        c_code = codegen.compile(program)

        with open(out_path, "w", encoding="utf-8") as f:
            f.write(c_code)

        print(f"[SUCCESS] Generated native C99 code at: {out_path}")

    except (LexerError, ParserError, TypeError, OwnershipError, ModuleError) as e:
        print(e.span.format_diagnostic(source, e.message, "error"))
        sys.exit(1)
    except SMTVerificationError as e:
        print(e.span.format_diagnostic(source, e.format_details(), "proof_failure"))
        sys.exit(1)
    except Exception as e:
        print(f"error: Build failed: {e}")
        sys.exit(1)


def cmd_zk_export(args):
    """Synthesize and export Zero-Knowledge R1CS / PlonKish circuit artifacts."""
    file_path = args.file
    with open(file_path, "r", encoding="utf-8") as f:
        source = f.read()

    program = parse_source(source, file_path)
    compiler = ZKCircuitCompiler()

    for item in program.items:
        if hasattr(item, "name") and (args.circuit is None or item.name == args.circuit):
            if type(item).__name__ == "CircuitDecl":
                artifact = compiler.compile_circuit(item)
                out_name = f"{item.name}_r1cs.json"
                with open(out_name, "w", encoding="utf-8") as f:
                    json.dump(artifact, f, indent=2)
                print(f"[SUCCESS] ZK Circuit Exported: {out_name}")
                print(f"  * Constraints: {artifact['num_constraints']}")
                print(f"  * Variables:   {artifact['num_variables']}")
                print(f"  * Public Inputs:  {artifact['public_inputs']}")
                print(f"  * Private Inputs: {artifact['private_inputs']}")


def cmd_grad(args):
    """Perform automatic differentiation on a function and print gradient formula."""
    file_path = args.file
    with open(file_path, "r", encoding="utf-8") as f:
        source = f.read()

    program = parse_source(source, file_path)
    engine = AutoDiffEngine()

    for item in program.items:
        if type(item).__name__ == "FunctionDecl" and (args.func is None or item.name == args.func):
            grad_fn = engine.synthesize_grad_function(item, args.wrt)
            print(f"\033[1;36m[AutoDiff]\033[0m Gradient function for '{item.name}':")
            print(f"  fn {grad_fn.name}(...) -> ...")
            print(f"  Result expression: {grad_fn.body.result_expr}")


def cmd_repl(args):
    """Interactive Axiom REPL with live SMT theorem proving."""
    print("╔════════════════════════════════════════════════════════════════╗")
    print("║            Axiom Universal Language REPL (v1.0.0)              ║")
    print("║  Type expressions or functions. Auto-verified via SMT + Z3.    ║")
    print("║  Type ':exit' to quit, ':help' for commands.                   ║")
    print("╚════════════════════════════════════════════════════════════════╝\n")

    interpreter = AxiomInterpreter()

    while True:
        try:
            line = input("axiom> ").strip()
            if not line:
                continue
            if line in (":exit", ":quit"):
                break
            if line == ":help":
                print("Commands:\n  :exit - Exit REPL\n  :gas - Show total gas used\n")
                continue
            if line == ":gas":
                print(f"Gas used so far: {interpreter.gas_used:,}")
                continue

            # Wrap in function if expression
            src = line if ("fn " in line or "struct " in line or "circuit " in line) else f"fn repl_eval() {{ {line} }}"
            program = parse_source(src, "<repl>")
            checker = TypeChecker(enable_smt_proofs=True)
            checker.check_program(program)
            interpreter.load_program(program)

            if "fn " not in line and "struct " not in line:
                res = interpreter.run_function("repl_eval", [])
                print(f"=> {res}")

        except (LexerError, ParserError, TypeError, OwnershipError) as e:
            print(f"\033[1;31mError:\033[0m {e.message}")
        except SMTVerificationError as e:
            print(f"\033[1;35mProof Error:\033[0m {e.format_details()}")
        except Exception as e:
            print(f"\033[1;31mError:\033[0m {e}")


def main():
    parser = argparse.ArgumentParser(description="Axiom Language Compiler & Toolchain")
    subparsers = parser.add_subparsers(dest="command", help="Command to execute")

    # check
    p_check = subparsers.add_parser("check", help="Typecheck and formally verify Axiom source")
    p_check.add_argument("file", help="Axiom source file (.ax)")

    # prove
    p_prove = subparsers.add_parser("prove", help="Run SMT formal verification proofs")
    p_prove.add_argument("file", help="Axiom source file (.ax)")

    # run
    p_run = subparsers.add_parser("run", help="Run Axiom program on deterministic VM")
    p_run.add_argument("file", help="Axiom source file (.ax)")
    p_run.add_argument("--gas-limit", type=int, default=10_000_000, help="Gas limit for VM execution")
    p_run.add_argument("--no-prove", action="store_true", help="Skip compile-time SMT proof checks")

    # build
    p_build = subparsers.add_parser("build", help="Transpile Axiom code to C99 native code")
    p_build.add_argument("file", help="Axiom source file (.ax)")
    p_build.add_argument("-o", "--out", help="Output C file path")

    # zk-export
    p_zk = subparsers.add_parser("zk-export", help="Synthesize and export ZK R1CS circuit")
    p_zk.add_argument("file", help="Axiom source file (.ax)")
    p_zk.add_argument("--circuit", help="Specific circuit name to export")

    # grad
    p_grad = subparsers.add_parser("grad", help="Synthesize symbolic gradient of a function")
    p_grad.add_argument("file", help="Axiom source file (.ax)")
    p_grad.add_argument("--func", help="Target function to differentiate")
    p_grad.add_argument("--wrt", help="Parameter to differentiate with respect to")

    # repl
    subparsers.add_parser("repl", help="Start interactive Axiom REPL")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    cmds = {
        "check": cmd_check,
        "prove": cmd_prove,
        "run": cmd_run,
        "build": cmd_build,
        "zk-export": cmd_zk_export,
        "grad": cmd_grad,
        "repl": cmd_repl,
    }
    try:
        cmds[args.command](args)
    except Exception as e:
        print(f"error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
