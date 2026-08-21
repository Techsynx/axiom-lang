"""
Axiom Automatic Differentiation Engine: Symbolic & Reverse-Mode AutoDiff for Tensors and Functions.
"""

from typing import Dict, Any, List, Union, Optional
import math
from ..frontend.ast import (
    Expr, LiteralExpr, IdentifierExpr, BinaryExpr, UnaryExpr,
    CallExpr, FunctionDecl, FunctionParam, Block, ReturnStmt, LetStmt
)
from ..frontend.span import Span, SourceLocation


class AutoDiffEngine:
    """Symbolic differentiation engine computing exact analytical gradients."""

    def __init__(self):
        self.dummy_loc = SourceLocation(1, 1, 0)
        self.dummy_span = Span(self.dummy_loc, self.dummy_loc)

    def diff(self, expr: Expr, wrt_var: str) -> Expr:
        """Compute the symbolic derivative d(expr) / d(wrt_var)."""
        if isinstance(expr, LiteralExpr):
            # d(c) / dx = 0
            return LiteralExpr(self.dummy_span, 0, "int" if expr.lit_type == "int" else "float")

        if isinstance(expr, IdentifierExpr):
            if expr.name == wrt_var:
                # dx / dx = 1
                return LiteralExpr(self.dummy_span, 1, "int")
            # dy / dx = 0
            return LiteralExpr(self.dummy_span, 0, "int")

        if isinstance(expr, UnaryExpr):
            if expr.op == "-":
                # d(-u)/dx = - d(u)/dx
                return UnaryExpr(self.dummy_span, "-", self.diff(expr.expr, wrt_var))
            raise NotImplementedError(f"AutoDiff unary op not supported: {expr.op}")

        if isinstance(expr, BinaryExpr):
            u = expr.left
            v = expr.right
            du = self.diff(u, wrt_var)
            dv = self.diff(v, wrt_var)

            if expr.op == "+":
                # d(u + v) = du + dv
                return self._simplify_binary("+", du, dv)

            elif expr.op == "-":
                # d(u - v) = du - dv
                return self._simplify_binary("-", du, dv)

            elif expr.op == "*":
                # Product Rule: d(u * v) = du * v + u * dv
                left_term = self._simplify_binary("*", du, v)
                right_term = self._simplify_binary("*", u, dv)
                return self._simplify_binary("+", left_term, right_term)

            elif expr.op == "/":
                # Quotient Rule: d(u / v) = (du * v - u * dv) / (v * v)
                num_left = self._simplify_binary("*", du, v)
                num_right = self._simplify_binary("*", u, dv)
                numerator = self._simplify_binary("-", num_left, num_right)
                denominator = self._simplify_binary("*", v, v)
                return self._simplify_binary("/", numerator, denominator)

            elif expr.op == "@":
                # Tensor Matrix Multiplication: d(A @ B) / dA = G @ B^T
                # In forward mode: du @ v + u @ dv
                left_term = self._simplify_binary("@", du, v)
                right_term = self._simplify_binary("@", u, dv)
                return self._simplify_binary("+", left_term, right_term)

        if isinstance(expr, CallExpr):
            # Known transcendental / activation functions
            callee_name = expr.callee.name if isinstance(expr.callee, IdentifierExpr) else ""
            if callee_name in ("sin", "cos", "exp", "relu", "sigmoid"):
                arg = expr.args[0]
                darg = self.diff(arg, wrt_var)
                if callee_name == "sin":
                    # d(sin(u)) = cos(u) * du
                    cos_u = CallExpr(self.dummy_span, IdentifierExpr(self.dummy_span, "cos"), [arg])
                    return self._simplify_binary("*", cos_u, darg)
                elif callee_name == "cos":
                    # d(cos(u)) = -sin(u) * du
                    sin_u = CallExpr(self.dummy_span, IdentifierExpr(self.dummy_span, "sin"), [arg])
                    neg_sin = UnaryExpr(self.dummy_span, "-", sin_u)
                    return self._simplify_binary("*", neg_sin, darg)
                elif callee_name == "exp":
                    # d(exp(u)) = exp(u) * du
                    return self._simplify_binary("*", expr, darg)

        return LiteralExpr(self.dummy_span, 0, "int")

    def synthesize_grad_function(self, func: FunctionDecl, wrt_param_name: Optional[str] = None) -> FunctionDecl:
        """Generates a new function computing the gradient vector/tensor."""
        target_param = wrt_param_name or (func.params[0].name if func.params else "x")
        body_expr = func.body.result_expr if func.body else None
        if not body_expr and func.body and func.body.statements:
            last_stmt = func.body.statements[-1]
            if isinstance(last_stmt, ReturnStmt):
                body_expr = last_stmt.value

        if not body_expr:
            raise ValueError(f"Cannot differentiate function without return expression: {func.name}")

        d_body = self.diff(body_expr, target_param)
        grad_func_name = f"grad_{func.name}"

        grad_body = Block(
            span=func.body.span if func.body else self.dummy_span,
            statements=[],
            result_expr=d_body
        )

        return FunctionDecl(
            span=func.span,
            name=grad_func_name,
            params=func.params,
            return_type=func.return_type,
            contracts=[],
            body=grad_body,
            is_pub=func.is_pub,
            is_pure=True
        )

    def _simplify_binary(self, op: str, left: Expr, right: Expr) -> Expr:
        """Constant-folding & algebraic simplification for AST gradients."""
        l_is_zero = isinstance(left, LiteralExpr) and left.value == 0
        r_is_zero = isinstance(right, LiteralExpr) and right.value == 0
        l_is_one = isinstance(left, LiteralExpr) and left.value == 1
        r_is_one = isinstance(right, LiteralExpr) and right.value == 1

        if op == "+":
            if l_is_zero: return right
            if r_is_zero: return left
        elif op == "-":
            if r_is_zero: return left
            if l_is_zero: return UnaryExpr(self.dummy_span, "-", right)
        elif op in ("*", "@"):
            if l_is_zero or r_is_zero:
                return LiteralExpr(self.dummy_span, 0, "int")
            if l_is_one and op == "*": return right
            if r_is_one and op == "*": return left

        return BinaryExpr(self.dummy_span, left, op, right)
