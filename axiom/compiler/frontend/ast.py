"""
Axiom Abstract Syntax Tree (AST) definitions.
"""

from dataclasses import dataclass
from typing import List, Optional, Dict, Union
from .span import Span


# ============================================================================
# Base Node
# ============================================================================

@dataclass
class ASTNode:
    span: Span


# ============================================================================
# Type Annotations
# ============================================================================

@dataclass
class TypeNode(ASTNode):
    pass


@dataclass
class PrimitiveTypeNode(TypeNode):
    name: str  # u8..u128, i8..i128, f32, f64, bool, str


@dataclass
class TensorTypeNode(TypeNode):
    element_type: TypeNode
    shape: List[str]  # e.g., ["B", "128", "512"] or [10, 20]


@dataclass
class FieldTypeNode(TypeNode):
    curve_or_modulus: str  # e.g., "BN254", "BLS12_381", "Goldilocks"


@dataclass
class CustomTypeNode(TypeNode):
    name: str
    generic_args: List[TypeNode]


@dataclass
class ArrayTypeNode(TypeNode):
    element_type: TypeNode
    length: int


@dataclass
class TupleTypeNode(TypeNode):
    types: List[TypeNode]


# ============================================================================
# Expressions
# ============================================================================

@dataclass
class Expr(ASTNode):
    pass


@dataclass
class LiteralExpr(Expr):
    value: Union[int, float, str, bool, None]
    lit_type: str  # "int", "float", "str", "bool", "nil"


@dataclass
class IdentifierExpr(Expr):
    name: str


@dataclass
class BinaryExpr(Expr):
    left: Expr
    op: str  # "+", "-", "*", "/", "%", "@", "==", "!=", "<", "<=", ">", ">=", "&&", "||"
    right: Expr


@dataclass
class UnaryExpr(Expr):
    op: str  # "!", "-", "&", "&mut", "*"
    expr: Expr


@dataclass
class CallExpr(Expr):
    callee: Expr
    args: List[Expr]


@dataclass
class MemberExpr(Expr):
    obj: Expr
    member: str


@dataclass
class IndexExpr(Expr):
    target: Expr
    index: Expr


@dataclass
class ArrayExpr(Expr):
    elements: List[Expr]


@dataclass
class TupleExpr(Expr):
    elements: List[Expr]


@dataclass
class GradExpr(Expr):
    target_fn: Expr


@dataclass
class StructInitExpr(Expr):
    struct_name: str
    fields: Dict[str, Expr]


@dataclass
class IfExpr(Expr):
    condition: Expr
    then_branch: "Block"
    else_branch: Optional[Union["Block", "IfExpr"]] = None


# ============================================================================
# Statements
# ============================================================================

@dataclass
class Stmt(ASTNode):
    pass


@dataclass
class LetStmt(Stmt):
    name: str
    type_annotation: Optional[TypeNode]
    is_mut: bool
    init: Optional[Expr]


@dataclass
class AssignStmt(Stmt):
    target: Expr
    op: str  # "=", "+=", "-=", "*=", "/="
    value: Expr


@dataclass
class ReturnStmt(Stmt):
    value: Optional[Expr]


@dataclass
class ExprStmt(Stmt):
    expr: Expr


@dataclass
class AssertStmt(Stmt):
    condition: Expr
    message: Optional[str] = None


@dataclass
class ProveStmt(Stmt):
    invariants: List[Expr]


@dataclass
class BreakStmt(Stmt):
    pass


@dataclass
class ContinueStmt(Stmt):
    pass


@dataclass
class WhileStmt(Stmt):
    condition: Expr
    body: "Block"


@dataclass
class ForStmt(Stmt):
    var_name: str
    start_expr: Expr
    end_expr: Expr
    body: "Block"


@dataclass
class Block(Expr):
    statements: List[Stmt]
    result_expr: Optional[Expr] = None


# ============================================================================
# Declarations & Contracts
# ============================================================================

@dataclass
class ContractClause(ASTNode):
    kind: str  # "requires", "ensures", "invariant"
    condition: Expr


@dataclass
class FunctionParam(ASTNode):
    name: str
    type_annotation: TypeNode
    is_mut: bool = False


@dataclass
class FunctionDecl(ASTNode):
    name: str
    params: List[FunctionParam]
    return_type: Optional[TypeNode]
    contracts: List[ContractClause]
    body: Optional[Block]
    is_pub: bool = False
    is_pure: bool = False
    generic_params: List[str] = None


@dataclass
class StructField(ASTNode):
    name: str
    type_annotation: TypeNode
    is_pub: bool = False


@dataclass
class StructDecl(ASTNode):
    name: str
    fields: List[StructField]
    is_linear: bool = False
    is_pub: bool = False
    generic_params: List[str] = None


@dataclass
class CircuitInput(ASTNode):
    name: str
    type_annotation: TypeNode
    is_public: bool = False  # public vs private witness


@dataclass
class CircuitDecl(ASTNode):
    name: str
    inputs: List[CircuitInput]
    constraints_body: Block


@dataclass
class EffectOp(ASTNode):
    name: str
    params: List[FunctionParam]
    return_type: Optional[TypeNode]


@dataclass
class EffectDecl(ASTNode):
    name: str
    operations: List[EffectOp]


@dataclass
class WithHandleStmt(Stmt):
    effect_name: str
    handlers: List[FunctionDecl]
    body: Block


@dataclass
class TypeAliasDecl(ASTNode):
    name: str
    base_type: TypeNode
    predicate: Optional[Expr] = None


@dataclass
class ModuleDecl(ASTNode):
    path: List[str]


@dataclass
class ImportDecl(ASTNode):
    path: List[str]
    symbols: List[str]


@dataclass
class Program(ASTNode):
    items: List[ASTNode]
