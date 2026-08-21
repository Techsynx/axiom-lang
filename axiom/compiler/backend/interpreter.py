"""
Axiom Deterministic Virtual Machine & Interpreter with Gas Metering, Tensors, and Cryptography.
"""

from typing import Dict, Any, List, Optional, Union
import sys
import hashlib
import numpy as np
from ..frontend.ast import (
    Program, FunctionDecl, StructDecl, CircuitDecl, Block, Stmt,
    LetStmt, AssignStmt, ReturnStmt, ExprStmt, AssertStmt, WhileStmt,
    ForStmt, BreakStmt, ContinueStmt, WithHandleStmt, Expr, LiteralExpr, IdentifierExpr,
    BinaryExpr, UnaryExpr, CallExpr, MemberExpr, IndexExpr,
    ArrayExpr, TupleExpr, GradExpr, StructInitExpr, IfExpr
)
from ..frontend.span import Span
from ..ir.autodiff import AutoDiffEngine


class RuntimeError(Exception):
    def __init__(self, message: str, span: Optional[Span] = None):
        super().__init__(message)
        self.message = message
        self.span = span


class ReturnSignal(Exception):
    def __init__(self, value: Any):
        self.value = value


class BreakSignal(Exception):
    pass


class ContinueSignal(Exception):
    pass


class AxiomInterpreter:
    """High-performance deterministic evaluation engine with gas metering."""

    def __init__(self, gas_limit: int = 10_000_000, max_call_depth: int = 10_000):
        self.gas_limit = gas_limit
        self.gas_used = 0
        self.call_depth = 0
        self.max_call_depth = max_call_depth
        sys.setrecursionlimit(max(sys.getrecursionlimit(), max_call_depth * 10))
        self.functions: Dict[str, FunctionDecl] = {}
        self.structs: Dict[str, StructDecl] = {}
        self.circuits: Dict[str, CircuitDecl] = {}
        self.globals: Dict[str, Any] = {}
        self.scopes: List[Dict[str, Any]] = [{}]
        self.effect_handlers: Dict[str, Dict[str, Any]] = {}
        self.autodiff = AutoDiffEngine()

        self._register_builtins()

    def _consume_gas(self, amount: int = 1):
        self.gas_used += amount
        if self.gas_used > self.gas_limit:
            raise RuntimeError(f"Gas limit exceeded! Consumed {self.gas_used} gas units (limit: {self.gas_limit})")

    def _register_builtins(self):
        # Cryptographic primitives
        def poseidon_hash(*args):
            self._consume_gas(150)
            data = "".join(str(a) for a in args).encode()
            # Deterministic Poseidon simulation over BN254
            h = hashlib.sha256(b"poseidon_salt:" + data).hexdigest()
            return int(h, 16) % 21888242871839275222246405745257275088548364400416034343698204186575808495617

        def blake3_hash(data: str):
            self._consume_gas(80)
            return hashlib.blake2b(data.encode()).hexdigest()

        def keccak256_hash(data: str):
            self._consume_gas(100)
            return hashlib.sha3_256(data.encode()).hexdigest()

        def sha256_hash(data: str):
            self._consume_gas(90)
            return hashlib.sha256(data.encode()).hexdigest()

        # Tensor constructor
        def tensor_zeros(shape):
            self._consume_gas(50)
            return np.zeros(shape, dtype=np.float32)

        def tensor_ones(shape):
            self._consume_gas(50)
            return np.ones(shape, dtype=np.float32)

        def print_builtin(*args):
            out = " ".join(str(a) for a in args)
            print(f"[Axiom VM] {out}")
            return None

        self.globals["poseidon"] = poseidon_hash
        self.globals["blake3"] = blake3_hash
        self.globals["keccak256"] = keccak256_hash
        self.globals["sha256"] = sha256_hash
        self.globals["zeros"] = tensor_zeros
        self.globals["ones"] = tensor_ones
        self.globals["print"] = print_builtin

    def enter_scope(self):
        self.scopes.append({})

    def exit_scope(self):
        self.scopes.pop()

    def set_var(self, name: str, value: Any):
        self.scopes[-1][name] = value

    def get_var(self, name: str, span: Optional[Span] = None) -> Any:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        if name in self.globals:
            return self.globals[name]
        if name in self.functions:
            return self.functions[name]
        raise RuntimeError(f"Undefined variable or identifier: '{name}'", span)

    def load_program(self, program: Program):
        for item in program.items:
            if isinstance(item, FunctionDecl):
                self.functions[item.name] = item
            elif isinstance(item, StructDecl):
                self.structs[item.name] = item
            elif isinstance(item, CircuitDecl):
                self.circuits[item.name] = item

    def run_function(self, name: str, args: List[Any]) -> Any:
        if name not in self.functions:
            raise RuntimeError(f"Function '{name}' not found in program")
        fn_decl = self.functions[name]
        return self.call_function(fn_decl, args)

    def call_function(self, func: FunctionDecl, args: List[Any]) -> Any:
        self._consume_gas(10)
        self.call_depth += 1
        if self.call_depth > self.max_call_depth:
            self.call_depth -= 1
            raise RuntimeError(f"Maximum recursion depth ({self.max_call_depth}) exceeded", func.span)

        self.enter_scope()

        for param, arg_val in zip(func.params, args):
            self.set_var(param.name, arg_val)

        res = None
        try:
            if func.body:
                res = self.eval_block(func.body)
        except ReturnSignal as ret:
            res = ret.value
        finally:
            self.call_depth -= 1
            self.exit_scope()

        return res

    def eval_block(self, block: Block) -> Any:
        self.enter_scope()
        res = None
        try:
            for stmt in block.statements:
                self.exec_stmt(stmt)
            if block.result_expr:
                res = self.eval_expr(block.result_expr)
        finally:
            self.exit_scope()
        return res

    def exec_stmt(self, stmt: Stmt):
        self._consume_gas(1)

        if isinstance(stmt, LetStmt):
            val = self.eval_expr(stmt.init) if stmt.init else None
            self.set_var(stmt.name, val)

        elif isinstance(stmt, AssignStmt):
            val = self.eval_expr(stmt.value)
            if isinstance(stmt.target, IdentifierExpr):
                # Update in existing scope
                found = False
                for scope in reversed(self.scopes):
                    if stmt.target.name in scope:
                        if stmt.op == "=": scope[stmt.target.name] = val
                        elif stmt.op == "+=": scope[stmt.target.name] += val
                        elif stmt.op == "-=": scope[stmt.target.name] -= val
                        elif stmt.op == "*=": scope[stmt.target.name] *= val
                        elif stmt.op == "/=": scope[stmt.target.name] /= val
                        found = True
                        break
                if not found:
                    self.set_var(stmt.target.name, val)
            elif isinstance(stmt.target, MemberExpr):
                obj = self.eval_expr(stmt.target.obj)
                if isinstance(obj, dict):
                    obj[stmt.target.member] = val
            elif isinstance(stmt.target, IndexExpr):
                target = self.eval_expr(stmt.target.target)
                idx = self.eval_expr(stmt.target.index)
                if not isinstance(target, (list, np.ndarray)):
                    raise RuntimeError(f"Cannot assign to index of non-array object of type '{type(target).__name__}'", stmt.target.span)
                if not isinstance(idx, int) or isinstance(idx, bool):
                    raise RuntimeError(f"Array index must be an integer, got '{type(idx).__name__}'", stmt.target.index.span)
                if idx < 0 or idx >= len(target):
                    raise RuntimeError(f"Array index out of bounds: index {idx} out of range for length {len(target)}", stmt.target.span)
                if stmt.op == "=": target[idx] = val
                elif stmt.op == "+=": target[idx] += val
                elif stmt.op == "-=": target[idx] -= val
                elif stmt.op == "*=": target[idx] *= val
                elif stmt.op == "/=": target[idx] //= val

        elif isinstance(stmt, ReturnStmt):
            val = self.eval_expr(stmt.value) if stmt.value else None
            raise ReturnSignal(val)

        elif isinstance(stmt, ExprStmt):
            self.eval_expr(stmt.expr)

        elif isinstance(stmt, AssertStmt):
            cond_val = self.eval_expr(stmt.condition)
            if not cond_val:
                msg = stmt.message or "Assertion failed"
                raise RuntimeError(f"AssertionError: {msg}", stmt.span)

        elif isinstance(stmt, BreakStmt):
            raise BreakSignal()

        elif isinstance(stmt, ContinueStmt):
            raise ContinueSignal()

        elif isinstance(stmt, WhileStmt):
            while self.eval_expr(stmt.condition):
                self._consume_gas(2)
                try:
                    self.eval_block(stmt.body)
                except BreakSignal:
                    break
                except ContinueSignal:
                    continue

        elif isinstance(stmt, ForStmt):
            start = self.eval_expr(stmt.start_expr)
            end = self.eval_expr(stmt.end_expr)
            for i in range(int(start), int(end)):
                self._consume_gas(2)
                self.enter_scope()
                self.set_var(stmt.var_name, i)
                try:
                    self.eval_block(stmt.body)
                except BreakSignal:
                    self.exit_scope()
                    break
                except ContinueSignal:
                    self.exit_scope()
                    continue
                self.exit_scope()

        elif isinstance(stmt, WithHandleStmt):
            prev_handlers = dict(self.effect_handlers)
            handlers_dict = {}
            for h in stmt.handlers:
                handlers_dict[h.name] = h
            self.effect_handlers[stmt.effect_name] = handlers_dict
            try:
                self.eval_block(stmt.body)
            finally:
                self.effect_handlers = prev_handlers

    def eval_expr(self, expr: Expr) -> Any:
        self._consume_gas(1)

        if isinstance(expr, LiteralExpr):
            return expr.value

        if isinstance(expr, IdentifierExpr):
            return self.get_var(expr.name, expr.span)

        if isinstance(expr, UnaryExpr):
            sub = self.eval_expr(expr.expr)
            if expr.op == "-":
                return -sub
            elif expr.op == "!":
                return not sub
            return sub

        if isinstance(expr, BinaryExpr):
            # Short-circuit logical ops
            if expr.op == "&&":
                l_val = self.eval_expr(expr.left)
                return l_val and self.eval_expr(expr.right)
            if expr.op == "||":
                l_val = self.eval_expr(expr.left)
                return l_val or self.eval_expr(expr.right)

            l_val = self.eval_expr(expr.left)
            r_val = self.eval_expr(expr.right)

            # Tensor Matrix Multiplication @
            if expr.op == "@":
                self._consume_gas(100)
                l_mat = np.array(l_val)
                r_mat = np.array(r_val)
                return np.matmul(l_mat, r_mat)

            ops = {
                "+": lambda a, b: a + b,
                "-": lambda a, b: a - b,
                "*": lambda a, b: a * b,
                "/": lambda a, b: a / b if isinstance(a, float) or isinstance(b, float) else a // b,
                "%": lambda a, b: a % b,
                "==": lambda a, b: a == b,
                "!=": lambda a, b: a != b,
                "<": lambda a, b: a < b,
                "<=": lambda a, b: a <= b,
                ">": lambda a, b: a > b,
                ">=": lambda a, b: a >= b,
            }
            if expr.op in ops:
                try:
                    raw_res = ops[expr.op](l_val, r_val)
                except ZeroDivisionError:
                    raise RuntimeError("Division by zero error", expr.span)
                if isinstance(raw_res, int) and not isinstance(raw_res, bool):
                    # 64-bit two's complement integer wrapping
                    raw_res = (raw_res + (1 << 63)) % (1 << 64) - (1 << 63)
                return raw_res
            raise RuntimeError(f"Unsupported binary operator: {expr.op}", expr.span)

        if isinstance(expr, CallExpr):
            # Check if this is an effect operation
            if isinstance(expr.callee, MemberExpr) and isinstance(expr.callee.obj, IdentifierExpr):
                eff_name = expr.callee.obj.name
                op_name = expr.callee.member
                if eff_name in self.effect_handlers and op_name in self.effect_handlers[eff_name]:
                    h_func = self.effect_handlers[eff_name][op_name]
                    arg_vals = [self.eval_expr(a) for a in expr.args]
                    return self.call_function(h_func, arg_vals)

            callee = None
            if isinstance(expr.callee, IdentifierExpr):
                try:
                    callee = self.get_var(expr.callee.name, expr.callee.span)
                except RuntimeError:
                    pass

            if callee is None:
                callee = self.eval_expr(expr.callee)

            arg_vals = [self.eval_expr(a) for a in expr.args]
            if isinstance(callee, FunctionDecl):
                return self.call_function(callee, arg_vals)
            elif callable(callee):
                return callee(*arg_vals)
            raise RuntimeError(f"Callee is not callable: {callee}", expr.span)

        if isinstance(expr, MemberExpr):
            obj = self.eval_expr(expr.obj)
            if isinstance(obj, dict):
                return obj.get(expr.member, None)
            if hasattr(obj, expr.member):
                attr = getattr(obj, expr.member)
                if callable(attr):
                    return attr
                return attr
            raise RuntimeError(f"Object has no member '{expr.member}'", expr.span)

        if isinstance(expr, IndexExpr):
            target = self.eval_expr(expr.target)
            idx = self.eval_expr(expr.index)
            if not isinstance(target, (list, tuple, np.ndarray)):
                raise RuntimeError(f"Cannot index non-array object of type '{type(target).__name__}'", expr.span)
            if not isinstance(idx, int) or isinstance(idx, bool):
                raise RuntimeError(f"Array index must be an integer, got '{type(idx).__name__}'", expr.index.span)
            if idx < 0 or idx >= len(target):
                raise RuntimeError(f"Array index out of bounds: index {idx} out of range for length {len(target)}", expr.span)
            return target[idx]

        if isinstance(expr, ArrayExpr):
            return [self.eval_expr(e) for e in expr.elements]

        if isinstance(expr, TupleExpr):
            return tuple(self.eval_expr(e) for e in expr.elements)

        if isinstance(expr, StructInitExpr):
            fields_val = {f: self.eval_expr(val_expr) for f, val_expr in expr.fields.items()}
            return {"_struct": expr.struct_name, **fields_val}

        if isinstance(expr, GradExpr):
            # Synthesize gradient function and return callable
            if isinstance(expr.target_fn, IdentifierExpr):
                target_fn_decl = self.functions[expr.target_fn.name]
                grad_decl = self.autodiff.synthesize_grad_function(target_fn_decl)
                return lambda *args: self.call_function(grad_decl, list(args))

        if isinstance(expr, IfExpr):
            cond = self.eval_expr(expr.condition)
            if cond:
                return self.eval_block(expr.then_branch)
            elif expr.else_branch:
                if isinstance(expr.else_branch, Block):
                    return self.eval_block(expr.else_branch)
                elif isinstance(expr.else_branch, Expr):
                    return self.eval_expr(expr.else_branch)
            return None

        if isinstance(expr, Block):
            return self.eval_block(expr)

        return None
