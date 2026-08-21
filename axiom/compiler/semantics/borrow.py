"""
Axiom Linear & Affine Resource Ownership Checker.
Ensures resources marked 'linear' are consumed exactly once, preventing double-spending and leaks.
"""

from typing import Dict, Set, Optional, List
from enum import Enum, auto
from ..frontend.ast import (
    ASTNode, Block, Stmt, LetStmt, AssignStmt, ReturnStmt, ExprStmt,
    Expr, IdentifierExpr, CallExpr, MemberExpr, BinaryExpr, IfExpr,
    FunctionDecl, StructInitExpr
)
from ..frontend.span import Span
from .types import AxiomType, LinearStructType


class LinearResourceState(Enum):
    UNINITIALIZED = auto()
    ACTIVE = auto()
    CONSUMED = auto()


class OwnershipError(Exception):
    def __init__(self, message: str, span: Span):
        super().__init__(message)
        self.message = message
        self.span = span


class LinearOwnershipChecker:
    """Tracks linear resource variables throughout control flow."""

    def __init__(self, linear_type_names: Set[str]):
        self.linear_type_names = linear_type_names
        self.scopes: List[Dict[str, LinearResourceState]] = [{}]
        self.var_spans: Dict[str, Span] = {}

    def _is_linear_type(self, type_node) -> bool:
        if type_node is None:
            return False
        tname = getattr(type_node, "name", "")
        return tname in self.linear_type_names

    def enter_scope(self):
        self.scopes.append({})

    def exit_scope(self, span: Span):
        current_scope = self.scopes.pop()
        # Enforce that all linear variables in this scope were consumed
        for var_name, state in current_scope.items():
            if state == LinearResourceState.ACTIVE:
                v_span = self.var_spans.get(var_name, span)
                raise OwnershipError(
                    f"Linear resource '{var_name}' dropped without being consumed! "
                    "Linear assets must be explicitly moved, spent, or returned.",
                    v_span
                )

    def declare_var(self, name: str, is_linear: bool, span: Span):
        if is_linear:
            self.scopes[-1][name] = LinearResourceState.ACTIVE
            self.var_spans[name] = span

    def use_var(self, name: str, span: Span, is_move: bool = True):
        for scope in reversed(self.scopes):
            if name in scope:
                state = scope[name]
                if state == LinearResourceState.CONSUMED:
                    raise OwnershipError(
                        f"Use of consumed linear resource '{name}'. "
                        "Double-spending or re-using a consumed linear asset is prohibited!",
                        span
                    )
                if is_move:
                    scope[name] = LinearResourceState.CONSUMED
                return

    def check_function(self, func: FunctionDecl):
        self.enter_scope()

        linear_params = []
        for p in func.params:
            is_lin = self._is_linear_type(p.type_annotation)
            if is_lin:
                self.declare_var(p.name, True, p.span)
                linear_params.append(p.name)

        if func.body:
            self._check_block(func.body)

        # Function parameters that are linear are consumed by the function execution
        for p_name in linear_params:
            if p_name in self.scopes[-1]:
                self.scopes[-1][p_name] = LinearResourceState.CONSUMED

        self.exit_scope(func.span)

    def _check_block(self, block: Block):
        for stmt in block.statements:
            self._check_stmt(stmt)

        if block.result_expr:
            self._check_expr(block.result_expr, is_move=True)

    def _check_stmt(self, stmt: Stmt):
        if isinstance(stmt, LetStmt):
            is_lin = self._is_linear_type(stmt.type_annotation)
            if isinstance(stmt.init, StructInitExpr) and stmt.init.struct_name in self.linear_type_names:
                is_lin = True
            if stmt.init:
                self._check_expr(stmt.init, is_move=True)
            if is_lin:
                self.declare_var(stmt.name, True, stmt.span)

        elif isinstance(stmt, ReturnStmt):
            if stmt.value:
                self._check_expr(stmt.value, is_move=True)

        elif isinstance(stmt, ExprStmt):
            self._check_expr(stmt.expr, is_move=False)

        elif isinstance(stmt, AssignStmt):
            self._check_expr(stmt.value, is_move=True)

    def _check_expr(self, expr: Expr, is_move: bool):
        if isinstance(expr, IdentifierExpr):
            self.use_var(expr.name, expr.span, is_move=is_move)

        elif isinstance(expr, CallExpr):
            self._check_expr(expr.callee, is_move=False)
            for arg in expr.args:
                # Passing arguments to functions moves ownership
                self._check_expr(arg, is_move=True)

        elif isinstance(expr, MemberExpr):
            self._check_expr(expr.obj, is_move=False)

        elif isinstance(expr, BinaryExpr):
            self._check_expr(expr.left, is_move=False)
            self._check_expr(expr.right, is_move=False)

        elif isinstance(expr, StructInitExpr):
            for field_expr in expr.fields.values():
                self._check_expr(field_expr, is_move=True)

        elif isinstance(expr, IfExpr):
            self._check_expr(expr.condition, is_move=False)
            self.enter_scope()
            self._check_block(expr.then_branch)
            self.exit_scope(expr.then_branch.span)
            if expr.else_branch:
                self.enter_scope()
                if isinstance(expr.else_branch, Block):
                    self._check_block(expr.else_branch)
                self.exit_scope(expr.else_branch.span)
