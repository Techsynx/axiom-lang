"""
Axiom Intermediate Representation (AIR): Multi-Tier SSA/Dialect IR with AutoDiff, Tensors, and ZK.
"""

from dataclasses import dataclass
from typing import List, Dict, Any, Optional
from enum import Enum, auto


class OpCode(Enum):
    # Constants & Primitives
    CONST_INT = auto()
    CONST_FLOAT = auto()
    CONST_BOOL = auto()
    CONST_STR = auto()

    # Arithmetic & Logic
    ADD = auto()
    SUB = auto()
    MUL = auto()
    DIV = auto()
    MOD = auto()
    NEG = auto()
    NOT = auto()

    # Comparisons
    EQ = auto()
    NEQ = auto()
    LT = auto()
    LTE = auto()
    GT = auto()
    GTE = auto()

    # Tensor Operations (Differentiable)
    TENSOR_ALLOC = auto()
    TENSOR_MATMUL = auto()  # @ operator
    TENSOR_TRANSPOSE = auto()
    TENSOR_SUM = auto()
    TENSOR_GRAD = auto()

    # Cryptography & Zero-Knowledge Circuits
    FIELD_ADD = auto()
    FIELD_MUL = auto()
    POSEIDON_HASH = auto()
    ZK_R1CS_GATE = auto()    # (A * w) * (B * w) == (C * w)

    # Linear Resource Tracking
    ALLOC_LINEAR = auto()
    CONSUME_LINEAR = auto()

    # Control Flow
    JUMP = auto()
    JUMP_IF = auto()
    CALL = auto()
    RETURN = auto()

    # Algebraic Effects
    PERFORM_EFFECT = auto()
    HANDLE_EFFECT = auto()


@dataclass
class AIRInstruction:
    opcode: OpCode
    dest: Optional[str]
    args: List[Any]
    metadata: Dict[str, Any] = None

    def __repr__(self) -> str:
        dest_str = f"{self.dest} = " if self.dest else ""
        args_str = ", ".join(str(a) for a in self.args)
        return f"  {dest_str}{self.opcode.name} {args_str}"


@dataclass
class BasicBlock:
    label: str
    instructions: List[AIRInstruction]


@dataclass
class AIRFunction:
    name: str
    params: List[str]
    blocks: List[BasicBlock]
    is_pure: bool = False
    is_circuit: bool = False


@dataclass
class AIRModule:
    name: str
    functions: Dict[str, AIRFunction]
    circuits: Dict[str, Any]
