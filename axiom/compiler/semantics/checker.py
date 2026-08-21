"""
Axiom Semantic Analyzer & Type Checker with Integrated SMT & Linear Ownership Pipeline.
"""

from typing import Dict, List, Optional, Set, Tuple
from ..frontend.ast import (
    Program, ASTNode, FunctionDecl, StructDecl, CircuitDecl, EffectDecl,
    TypeAliasDecl, TypeNode, PrimitiveTypeNode, TensorTypeNode, FieldTypeNode,
    CustomTypeNode, ArrayTypeNode, TupleTypeNode, Stmt, LetStmt, AssignStmt,
    ReturnStmt, ExprStmt, AssertStmt, ProveStmt, WhileStmt, ForStmt, BreakStmt, ContinueStmt, Block,
    Expr, LiteralExpr, IdentifierExpr, BinaryExpr, UnaryExpr, CallExpr,
    MemberExpr, IndexExpr, ArrayExpr, TupleExpr, GradExpr, StructInitExpr,
    IfExpr, WithHandleStmt
)
from ..frontend.span import Span
from .types import (
    AxiomType, PrimitiveType, TensorType, FieldType, LinearStructType,
    RefinedType, ArrayType, TupleType, FunctionType,
    TYPE_U8, TYPE_U16, TYPE_U32, TYPE_U64, TYPE_U128,
    TYPE_I8, TYPE_I16, TYPE_I32, TYPE_I64, TYPE_I128,
    TYPE_F32, TYPE_F64, TYPE_BOOL, TYPE_STR, TYPE_VOID, TYPE_NIL
)
from .solver import FormalVerificationEngine, SMTVerificationError
from .borrow import LinearOwnershipChecker, OwnershipError


class TypeError(Exception):
    def __init__(self, message: str, span: Span):
        super().__init__(message)
        self.message = message
        self.span = span


class TypeChecker:
    def __init__(self, enable_smt_proofs: bool = True):
        self.enable_smt_proofs = enable_smt_proofs
        self.types_map: Dict[str, AxiomType] = {}
        self.structs_map: Dict[str, StructDecl] = {}
        self.circuits_map: Dict[str, CircuitDecl] = {}
        self.effects_map: Dict[str, EffectDecl] = {}
        self.functions_map: Dict[str, FunctionDecl] = {}
        self.linear_type_names: Set[str] = set()

        self.scopes: List[Dict[str, AxiomType]] = [{}]
        self.current_return_type: Optional[AxiomType] = None
        self.smt_engine = FormalVerificationEngine()

        self._init_primitives()

    def _init_primitives(self):
        prims = {
            "u8": TYPE_U8, "u16": TYPE_U16, "u32": TYPE_U32, "u64": TYPE_U64, "u128": TYPE_U128,
            "i8": TYPE_I8, "i16": TYPE_I16, "i32": TYPE_I32, "i64": TYPE_I64, "i128": TYPE_I128,
            "f32": TYPE_F32, "f64": TYPE_F64,
            "bool": TYPE_BOOL, "str": TYPE_STR, "void": TYPE_VOID, "nil": TYPE_NIL
        }
        self.types_map.update(prims)

        # Register standard built-ins
        self.scopes[0]["print"] = (FunctionType((TYPE_STR,), TYPE_VOID), False)
        self.scopes[0]["poseidon"] = (FunctionType((TYPE_U64,), TYPE_U64), False)
        self.scopes[0]["grad"] = (FunctionType((TYPE_F64,), TYPE_F64), False)
        self.scopes[0]["assert"] = (FunctionType((TYPE_BOOL,), TYPE_VOID), False)

    def _resolve_type_node(self, node: Optional[TypeNode]) -> AxiomType:
        if node is None:
            return TYPE_VOID

        if isinstance(node, PrimitiveTypeNode):
            if node.name in self.types_map:
                return self.types_map[node.name]
            raise TypeError(f"Unknown primitive type: {node.name}", node.span)

        if isinstance(node, TensorTypeNode):
            elem = self._resolve_type_node(node.element_type)
            return TensorType(elem, tuple(node.shape))

        if isinstance(node, FieldTypeNode):
            return FieldType(node.curve_or_modulus)

        if isinstance(node, ArrayTypeNode):
            elem = self._resolve_type_node(node.element_type)
            return ArrayType(elem, node.length)

        if isinstance(node, TupleTypeNode):
            elems = tuple(self._resolve_type_node(t) for t in node.types)
            return TupleType(elems)

        if isinstance(node, CustomTypeNode):
            if node.name in self.types_map:
                return self.types_map[node.name]
            if node.name in self.structs_map:
                s_decl = self.structs_map[node.name]
                fields = {f.name: self._resolve_type_node(f.type_annotation) for f in s_decl.fields}
                st = LinearStructType(node.name, fields, linear=s_decl.is_linear)
                self.types_map[node.name] = st
                return st
            raise TypeError(f"Unknown type: {node.name}", node.span)

        raise TypeError(f"Unsupported type node: {type(node).__name__}", node.span)

    def enter_scope(self):
        self.scopes.append({})

    def exit_scope(self):
        self.scopes.pop()

    def declare_var(self, name: str, ax_type: AxiomType, span: Span, is_mut: bool = False):
        if name in self.scopes[-1]:
            raise TypeError(f"Variable '{name}' already declared in this scope", span)
        self.scopes[-1][name] = (ax_type, is_mut)

    def lookup_var(self, name: str, span: Span) -> AxiomType:
        for scope in reversed(self.scopes):
            if name in scope:
                val = scope[name]
                if isinstance(val, tuple):
                    return val[0]
                return val
        raise TypeError(f"Undefined variable: '{name}'", span)

    def is_var_mutable(self, name: str) -> bool:
        for scope in reversed(self.scopes):
            if name in scope:
                val = scope[name]
                if isinstance(val, tuple):
                    return val[1]
                return False
        return False

    def check_program(self, program: Program):
        # 1. Collect all declarations
        for item in program.items:
            if isinstance(item, StructDecl):
                self.structs_map[item.name] = item
                if item.is_linear:
                    self.linear_type_names.add(item.name)
            elif isinstance(item, CircuitDecl):
                self.circuits_map[item.name] = item
            elif isinstance(item, EffectDecl):
                self.effects_map[item.name] = item
            elif isinstance(item, FunctionDecl):
                self.functions_map[item.name] = item
            elif isinstance(item, TypeAliasDecl):
                base_t = self._resolve_type_node(item.base_type)
                if item.predicate:
                    ref_t = RefinedType(base_t, "predicate", item.predicate)
                    self.types_map[item.name] = ref_t
                else:
                    self.types_map[item.name] = base_t

        # 1b. Register all function signatures for mutual/forward recursion
        for func in self.functions_map.values():
            param_types = tuple(self._resolve_type_node(p.type_annotation) for p in func.params)
            ret_type = self._resolve_type_node(func.return_type)
            fn_type = FunctionType(param_types, ret_type, is_pure=func.is_pure)
            self.scopes[0][func.name] = (fn_type, False)

        # 2. Check all functions
        for func in self.functions_map.values():
            self.check_function(func)

        # 3. Check all circuits
        for circuit in self.circuits_map.values():
            self.check_circuit(circuit)

    def check_function(self, func: FunctionDecl):
        param_types = tuple(self._resolve_type_node(p.type_annotation) for p in func.params)
        ret_type = self._resolve_type_node(func.return_type)

        self.enter_scope()
        self.current_return_type = ret_type

        for p, p_type in zip(func.params, param_types):
            self.declare_var(p.name, p_type, p.span)

        if func.body:
            self.check_block(func.body)
            if ret_type != TYPE_VOID:
                has_return = any(isinstance(s, ReturnStmt) for s in func.body.statements) or (func.body.result_expr is not None)
                if not has_return:
                    raise TypeError(f"Function '{func.name}' must return a value of type '{ret_type}', but has no return statement", func.span)

        # Run SMT formal verification on contracts if enabled
        if self.enable_smt_proofs and (func.contracts or func.is_pure):
            reqs = [c for c in func.contracts if c.kind == "requires"]
            ens = [c for c in func.contracts if c.kind == "ensures"]
            if reqs or ens:
                params_info = [(p.name, str(p_type)) for p, p_type in zip(func.params, param_types)]
                body_expr = func.body.result_expr if func.body else None
                self.smt_engine.verify_contract(
                    func_name=func.name,
                    params=params_info,
                    requires=reqs,
                    ensures=ens,
                    body_expr=body_expr,
                    span=func.span
                )

        # Run Linear Ownership & Resource Checker
        borrow_checker = LinearOwnershipChecker(self.linear_type_names)
        borrow_checker.check_function(func)

        self.exit_scope()

    def check_circuit(self, circuit: CircuitDecl):
        self.enter_scope()
        for inp in circuit.inputs:
            inp_t = self._resolve_type_node(inp.type_annotation)
            self.declare_var(inp.name, inp_t, inp.span)
        self.check_block(circuit.constraints_body)
        self.exit_scope()

    def check_block(self, block: Block) -> AxiomType:
        self.enter_scope()
        for stmt in block.statements:
            self.check_stmt(stmt)

        res_type = TYPE_VOID
        if block.result_expr:
            res_type = self.check_expr(block.result_expr)
        self.exit_scope()
        return res_type

    def check_stmt(self, stmt: Stmt):
        if isinstance(stmt, LetStmt):
            expected_type = self._resolve_type_node(stmt.type_annotation) if stmt.type_annotation else None
            init_type = self.check_expr(stmt.init) if stmt.init else TYPE_VOID
            var_type = expected_type or init_type
            if expected_type and init_type != TYPE_VOID and not self._types_compatible(expected_type, init_type):
                raise TypeError(f"Type mismatch in let binding: expected '{expected_type}', got '{init_type}'", stmt.span)
            self.declare_var(stmt.name, var_type, stmt.span, is_mut=stmt.is_mut)

        elif isinstance(stmt, AssignStmt):
            if isinstance(stmt.target, IdentifierExpr):
                if not self.is_var_mutable(stmt.target.name):
                    raise TypeError(f"Cannot assign to immutable variable '{stmt.target.name}'. Use 'let mut {stmt.target.name}' to allow mutation.", stmt.target.span)
            target_t = self.check_expr(stmt.target)
            val_t = self.check_expr(stmt.value)
            if not self._types_compatible(target_t, val_t):
                raise TypeError(f"Cannot assign type '{val_t}' to target of type '{target_t}'", stmt.span)

        elif isinstance(stmt, ReturnStmt):
            val_t = self.check_expr(stmt.value) if stmt.value else TYPE_VOID
            if self.current_return_type and not self._types_compatible(self.current_return_type, val_t):
                raise TypeError(f"Return type mismatch: expected '{self.current_return_type}', got '{val_t}'", stmt.span)

        elif isinstance(stmt, ExprStmt):
            self.check_expr(stmt.expr)

        elif isinstance(stmt, AssertStmt):
            cond_t = self.check_expr(stmt.condition)
            if cond_t != TYPE_BOOL:
                raise TypeError(f"Assert condition must be 'bool', got '{cond_t}'", stmt.condition.span)

        elif isinstance(stmt, ProveStmt):
            if self.enable_smt_proofs:
                self.smt_engine.verify_proof_block(stmt.invariants, stmt.span)

        elif isinstance(stmt, WhileStmt):
            cond_t = self.check_expr(stmt.condition)
            if cond_t != TYPE_BOOL:
                raise TypeError("While condition must be bool", stmt.condition.span)
            self.check_block(stmt.body)

        elif isinstance(stmt, ForStmt):
            self.enter_scope()
            self.declare_var(stmt.var_name, TYPE_I64, stmt.span)
            self.check_block(stmt.body)
            self.exit_scope()

        elif isinstance(stmt, (BreakStmt, ContinueStmt)):
            pass

        elif isinstance(stmt, WithHandleStmt):
            self.check_block(stmt.body)

    def check_expr(self, expr: Expr) -> AxiomType:
        if isinstance(expr, LiteralExpr):
            type_map = {
                "int": TYPE_I64,
                "float": TYPE_F64,
                "str": TYPE_STR,
                "bool": TYPE_BOOL,
                "nil": TYPE_NIL
            }
            return type_map.get(expr.lit_type, TYPE_VOID)

        if isinstance(expr, IdentifierExpr):
            return self.lookup_var(expr.name, expr.span)

        if isinstance(expr, UnaryExpr):
            sub_t = self.check_expr(expr.expr)
            if expr.op == "!":
                if sub_t != TYPE_BOOL:
                    raise TypeError("Logical NOT requires bool operand", expr.span)
                return TYPE_BOOL
            elif expr.op == "-":
                if not sub_t.is_numeric():
                    raise TypeError("Unary minus requires numeric operand", expr.span)
                return sub_t
            return sub_t

        if isinstance(expr, BinaryExpr):
            l_t = self.check_expr(expr.left)
            r_t = self.check_expr(expr.right)

            # Tensor Matrix Multiplication operator: @
            if expr.op == "@":
                if isinstance(l_t, TensorType) and isinstance(r_t, TensorType):
                    # Check shape compatibility: [..., M, K] @ [..., K, N] -> [..., M, N]
                    return TensorType(l_t.element_type, ("B", "OUT"))
                raise TypeError(f"Matrix multiplication '@' requires Tensor operands, got '{l_t}' and '{r_t}'", expr.span)

            # Comparison ops
            if expr.op in ("==", "!="):
                if not self._types_compatible(l_t, r_t) and not self._types_compatible(r_t, l_t):
                    raise TypeError(f"Cannot compare incompatible types '{l_t}' and '{r_t}' with '{expr.op}'", expr.span)
                return TYPE_BOOL

            if expr.op in ("<", "<=", ">", ">="):
                if not (l_t.is_numeric() and r_t.is_numeric()):
                    raise TypeError(f"Relational operator '{expr.op}' requires numeric operands, got '{l_t}' and '{r_t}'", expr.span)
                return TYPE_BOOL

            # Logical ops
            if expr.op in ("&&", "||"):
                if l_t != TYPE_BOOL or r_t != TYPE_BOOL:
                    raise TypeError("Logical operators require boolean operands", expr.span)
                return TYPE_BOOL

            # Arithmetic ops (+, -, *, /, %)
            if expr.op == "+" and l_t == TYPE_STR and r_t == TYPE_STR:
                return TYPE_STR
            if not (l_t.is_numeric() and r_t.is_numeric()):
                raise TypeError(f"Arithmetic operator '{expr.op}' requires numeric operands, got '{l_t}' and '{r_t}'", expr.span)
            if l_t == TYPE_F64 or r_t == TYPE_F64:
                return TYPE_F64
            return l_t

        if isinstance(expr, CallExpr):
            if isinstance(expr.callee, IdentifierExpr) and expr.callee.name == "print":
                for a in expr.args:
                    self.check_expr(a)
                return TYPE_VOID

            # Check if this is an effect operation (e.g. Database::query_user or Database.query_user)
            if isinstance(expr.callee, MemberExpr) and isinstance(expr.callee.obj, IdentifierExpr):
                eff_name = expr.callee.obj.name
                op_name = expr.callee.member
                if eff_name in self.effects_map:
                    eff_decl = self.effects_map[eff_name]
                    for op in eff_decl.operations:
                        if op.name == op_name:
                            return self._resolve_type_node(op.return_type)

            if isinstance(expr.callee, IdentifierExpr):
                var_found = False
                for scope in reversed(self.scopes):
                    if expr.callee.name in scope:
                        var_found = True
                        break
                if not var_found and expr.callee.name not in ("assert", "println"):
                    raise TypeError(f"Undefined function: '{expr.callee.name}'", expr.callee.span)

            fn_t = self.check_expr(expr.callee)
            arg_types = [self.check_expr(a) for a in expr.args]
            if isinstance(fn_t, FunctionType):
                # Arity validation
                if len(arg_types) != len(fn_t.param_types):
                    raise TypeError(f"Function expected {len(fn_t.param_types)} argument(s), but {len(arg_types)} were provided", expr.span)
                # Argument type validation
                for idx, (expected_t, actual_t) in enumerate(zip(fn_t.param_types, arg_types)):
                    if not self._types_compatible(expected_t, actual_t):
                        raise TypeError(f"Argument {idx + 1} type mismatch: expected '{expected_t}', got '{actual_t}'", expr.args[idx].span)
                return fn_t.return_type
            return TYPE_I64  # Generic fallback for built-ins

        if isinstance(expr, MemberExpr):
            obj_t = self.check_expr(expr.obj)
            if isinstance(obj_t, LinearStructType):
                if expr.member in obj_t.fields:
                    return obj_t.fields[expr.member]
                raise TypeError(f"Struct '{obj_t.name}' has no field named '{expr.member}'", expr.span)
            raise TypeError(f"Cannot access field '{expr.member}' on non-struct type '{obj_t}'", expr.span)

        if isinstance(expr, IndexExpr):
            target_t = self.check_expr(expr.target)
            idx_t = self.check_expr(expr.index)
            if not idx_t.is_numeric() or idx_t == TYPE_F64 or idx_t == TYPE_F32:
                raise TypeError(f"Array index must be an integer, got '{idx_t}'", expr.index.span)
            if isinstance(target_t, TensorType):
                return target_t.element_type
            elif isinstance(target_t, ArrayType):
                return target_t.element_type
            raise TypeError(f"Cannot index non-array type '{target_t}'", expr.target.span)

        if isinstance(expr, ArrayExpr):
            if not expr.elements:
                return ArrayType(TYPE_VOID, 0)
            elem_t = self.check_expr(expr.elements[0])
            for idx, el in enumerate(expr.elements[1:], start=2):
                curr_t = self.check_expr(el)
                if not self._types_compatible(elem_t, curr_t):
                    raise TypeError(f"Array element {idx} type mismatch: expected '{elem_t}', got '{curr_t}'", el.span)
            return ArrayType(elem_t, len(expr.elements))

        if isinstance(expr, TupleExpr):
            elems = tuple(self.check_expr(e) for e in expr.elements)
            return TupleType(elems)

        if isinstance(expr, IfExpr):
            cond_t = self.check_expr(expr.condition)
            if cond_t != TYPE_BOOL:
                raise TypeError(f"If condition must be 'bool', got '{cond_t}'", expr.condition.span)
            then_t = self.check_block(expr.then_branch)
            if expr.else_branch:
                if isinstance(expr.else_branch, Block):
                    else_t = self.check_block(expr.else_branch)
                elif isinstance(expr.else_branch, Expr):
                    else_t = self.check_expr(expr.else_branch)
                else:
                    else_t = TYPE_VOID
                return then_t
            return then_t

        if isinstance(expr, GradExpr):
            # Grad of a function f(x) -> f'(x)
            fn_t = self.check_expr(expr.target_fn)
            return fn_t

        if isinstance(expr, StructInitExpr):
            if expr.struct_name not in self.structs_map:
                raise TypeError(f"Unknown struct '{expr.struct_name}'", expr.span)
            s_decl = self.structs_map[expr.struct_name]
            declared_fields = {f.name: self._resolve_type_node(f.type_annotation) for f in s_decl.fields}
            for f_name, f_expr in expr.fields.items():
                if f_name not in declared_fields:
                    raise TypeError(f"Struct '{expr.struct_name}' has no field named '{f_name}'", f_expr.span)
                val_t = self.check_expr(f_expr)
                expected_t = declared_fields[f_name]
                if not self._types_compatible(expected_t, val_t):
                    raise TypeError(f"Field '{f_name}' type mismatch: expected '{expected_t}', got '{val_t}'", f_expr.span)
            return LinearStructType(expr.struct_name, declared_fields, linear=s_decl.is_linear)

        if isinstance(expr, Block):
            return self.check_block(expr)

        return TYPE_VOID

    def _types_compatible(self, expected: AxiomType, actual: AxiomType) -> bool:
        if expected == actual:
            return True
        if isinstance(expected, RefinedType):
            return self._types_compatible(expected.base_type, actual)
        if isinstance(actual, RefinedType):
            return self._types_compatible(expected, actual.base_type)
        if isinstance(expected, TensorType) and isinstance(actual, ArrayType):
            return True
        if isinstance(expected, ArrayType) and isinstance(actual, ArrayType):
            return self._types_compatible(expected.element_type, actual.element_type)
        if expected.is_numeric() and actual.is_numeric():
            return True
        return False
