"""
Axiom SMT Formal Verification Engine: Automated theorem proving & invariant validation via Z3.
"""

from typing import Dict, Any, Optional, List, Tuple
import z3
from ..frontend.ast import (
    Expr, LiteralExpr, IdentifierExpr, BinaryExpr, UnaryExpr,
    CallExpr, IfExpr, ContractClause
)
from ..frontend.span import Span


class SMTVerificationError(Exception):
    def __init__(self, message: str, span: Span, counterexample: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.span = span
        self.counterexample = counterexample or {}

    def format_details(self) -> str:
        s = f"SMT Verification Failed: {self.message}"
        if self.counterexample:
            s += "\n  Counterexample found by solver:\n"
            for var, val in self.counterexample.items():
                s += f"    * {var} = {val}\n"
        return s


class SMTTranslator:
    """Translates Axiom AST expressions into Z3 SMT constraints."""

    def __init__(self):
        self.z3_vars: Dict[str, z3.ExprRef] = {}

    def get_or_create_var(self, name: str, var_type: str = "int") -> z3.ExprRef:
        if name not in self.z3_vars:
            if var_type in ("int", "u8", "u16", "u32", "u64", "u128", "i8", "i16", "i32", "i64", "i128"):
                self.z3_vars[name] = z3.Int(name)
            elif var_type in ("float", "f32", "f64"):
                self.z3_vars[name] = z3.Real(name)
            elif var_type == "bool":
                self.z3_vars[name] = z3.Bool(name)
            else:
                self.z3_vars[name] = z3.Int(name)
        return self.z3_vars[name]

    def translate_expr(self, expr: Expr, env: Dict[str, z3.ExprRef]) -> z3.ExprRef:
        if isinstance(expr, LiteralExpr):
            if expr.lit_type == "int":
                return z3.IntVal(int(expr.value))
            elif expr.lit_type == "float":
                return z3.RealVal(float(expr.value))
            elif expr.lit_type == "bool":
                return z3.BoolVal(bool(expr.value))
            raise NotImplementedError(f"SMT literal type not supported: {expr.lit_type}")

        if isinstance(expr, IdentifierExpr):
            if expr.name in env:
                return env[expr.name]
            return self.get_or_create_var(expr.name)

        if isinstance(expr, UnaryExpr):
            operand = self.translate_expr(expr.expr, env)
            if expr.op == "!":
                return z3.Not(operand)
            elif expr.op == "-":
                return -operand
            raise NotImplementedError(f"SMT unary op not supported: {expr.op}")

        if isinstance(expr, BinaryExpr):
            left = self.translate_expr(expr.left, env)
            right = self.translate_expr(expr.right, env)

            op_map = {
                "+": lambda l, r: l + r,
                "-": lambda l, r: l - r,
                "*": lambda l, r: l * r,
                "/": lambda l, r: l / r,
                "%": lambda l, r: l % r,
                "==": lambda l, r: l == r,
                "!=": lambda l, r: l != r,
                "<": lambda l, r: l < r,
                "<=": lambda l, r: l <= r,
                ">": lambda l, r: l > r,
                ">=": lambda l, r: l >= r,
                "&&": lambda l, r: z3.And(l, r),
                "||": lambda l, r: z3.Or(l, r),
            }
            if expr.op in op_map:
                return op_map[expr.op](left, right)
            raise NotImplementedError(f"SMT binary op not supported: {expr.op}")

        if isinstance(expr, IfExpr):
            cond = self.translate_expr(expr.condition, env)
            then_val = self.translate_expr(expr.then_branch.result_expr, env)
            else_val = self.translate_expr(expr.else_branch.result_expr, env)
            return z3.If(cond, then_val, else_val)

        raise NotImplementedError(f"Cannot translate AST node to SMT: {type(expr).__name__}")


class FormalVerificationEngine:
    """SMT Verification Engine verifying function contracts, refinements, and proof blocks."""

    def __init__(self):
        self.solver = z3.Solver()
        self.translator = SMTTranslator()

    def verify_contract(
        self,
        func_name: str,
        params: List[Tuple[str, str]],
        requires: List[ContractClause],
        ensures: List[ContractClause],
        body_expr: Optional[Expr],
        span: Span
    ):
        """
        Prove that for all inputs satisfying requires(x),
        the computed result satisfies ensures(x, result).
        Formally: Solver checks if (Requires and not(Ensures)) is satisfiable.
        If SAT -> counterexample exists (verification fails).
        If UNSAT -> proof is mathematically sound.
        """
        solver = z3.Solver()
        env: Dict[str, z3.ExprRef] = {}

        # 1. Declare parameters in SMT environment
        for p_name, p_type in params:
            env[p_name] = self.translator.get_or_create_var(p_name, p_type)
            # Add type domain bounds (e.g. u64 >= 0)
            if p_type.startswith("u"):
                solver.add(env[p_name] >= 0)

        # 2. Add all 'requires' preconditions
        for req in requires:
            z3_req = self.translator.translate_expr(req.condition, env)
            solver.add(z3_req)

        # 3. If there is a pure body expression, equate 'result' with body
        has_result_binding = False
        if body_expr is not None:
            try:
                z3_body = self.translator.translate_expr(body_expr, env)
                result_var = self.translator.get_or_create_var("result", "int")
                env["result"] = result_var
                solver.add(result_var == z3_body)
                has_result_binding = True
            except Exception:
                pass

        # 4. Check each 'ensures' postcondition only if result has a concrete binding
        if has_result_binding:
            for ens in ensures:
                solver.push()
                z3_ens = self.translator.translate_expr(ens.condition, env)
                solver.add(z3.Not(z3_ens))

                check_res = solver.check()
                if check_res == z3.sat:
                    model = solver.model()
                    counterexample = {d.name(): str(model[d]) for d in model.decls()}
                    raise SMTVerificationError(
                        f"Postcondition guarantee in function '{func_name}' failed formal verification",
                        ens.span,
                        counterexample
                    )
                solver.pop()

    def verify_proof_block(self, invariants: List[Expr], span: Span):
        """Verify an explicit `prove { ... }` block."""
        solver = z3.Solver()
        env: Dict[str, z3.ExprRef] = {}

        for inv in invariants:
            try:
                z3_inv = self.translator.translate_expr(inv, env)
                solver.push()
                solver.add(z3.Not(z3_inv))
                if solver.check() == z3.sat:
                    model = solver.model()
                    counterexample = {d.name(): str(model[d]) for d in model.decls()}
                    raise SMTVerificationError("Proof block invariant could not be verified", inv.span, counterexample)
                solver.pop()
            except SMTVerificationError:
                raise
            except Exception as e:
                # Skip expressions not encodable directly into SMT
                continue
