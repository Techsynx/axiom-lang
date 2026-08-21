"""
Axiom Type System Definitions: Primitives, Linear Types, Refinements, Tensors, and Fields.
"""

from dataclasses import dataclass
from typing import List, Dict, Optional, Any


class AxiomType:
    def is_linear(self) -> bool:
        return False

    def is_numeric(self) -> bool:
        return False

    def is_tensor(self) -> bool:
        return False

    def is_field(self) -> bool:
        return False


@dataclass(frozen=True)
class PrimitiveType(AxiomType):
    name: str  # u8..u128, i8..i128, f32, f64, bool, str, nil, void

    def is_numeric(self) -> bool:
        return self.name in (
            "u8", "u16", "u32", "u64", "u128",
            "i8", "i16", "i32", "i64", "i128",
            "f32", "f64"
        )

    def is_integer(self) -> bool:
        return self.name.startswith("u") or self.name.startswith("i")

    def is_float(self) -> bool:
        return self.name in ("f32", "f64")

    def __str__(self) -> str:
        return self.name


@dataclass(frozen=True)
class TensorType(AxiomType):
    element_type: AxiomType
    shape: tuple  # tuple of dimensions e.g. (10, 20) or ("Batch", "128")

    def is_tensor(self) -> bool:
        return True

    def __str__(self) -> str:
        shape_str = ", ".join(str(d) for d in self.shape)
        return f"Tensor<{self.element_type}, [{shape_str}]>"


@dataclass(frozen=True)
class FieldType(AxiomType):
    curve_or_modulus: str  # "BN254", "BLS12_381", "Goldilocks"

    def is_field(self) -> bool:
        return True

    def __str__(self) -> str:
        return f"Field<{self.curve_or_modulus}>"


@dataclass(frozen=True)
class LinearStructType(AxiomType):
    name: str
    fields: Dict[str, AxiomType]
    linear: bool = True

    def is_linear(self) -> bool:
        return self.linear

    def __str__(self) -> str:
        prefix = "linear struct " if self.linear else "struct "
        return f"{prefix}{self.name}"


@dataclass(frozen=True)
class RefinedType(AxiomType):
    base_type: AxiomType
    predicate_name: str
    predicate_ast: Any = None

    def is_numeric(self) -> bool:
        return self.base_type.is_numeric()

    def __str__(self) -> str:
        return f"{self.base_type} where {self.predicate_name}"


@dataclass(frozen=True)
class ArrayType(AxiomType):
    element_type: AxiomType
    length: int

    def __str__(self) -> str:
        return f"[{self.element_type}; {self.length}]"


@dataclass(frozen=True)
class TupleType(AxiomType):
    types: tuple

    def __str__(self) -> str:
        return f"({', '.join(str(t) for t in self.types)})"


@dataclass(frozen=True)
class FunctionType(AxiomType):
    param_types: tuple
    return_type: AxiomType
    is_pure: bool = False

    def __str__(self) -> str:
        params_str = ", ".join(str(p) for p in self.param_types)
        pure_str = "pure " if self.is_pure else ""
        return f"{pure_str}fn({params_str}) -> {self.return_type}"


# Common Singleton Primitive Types
TYPE_U8 = PrimitiveType("u8")
TYPE_U16 = PrimitiveType("u16")
TYPE_U32 = PrimitiveType("u32")
TYPE_U64 = PrimitiveType("u64")
TYPE_U128 = PrimitiveType("u128")
TYPE_I8 = PrimitiveType("i8")
TYPE_I16 = PrimitiveType("i16")
TYPE_I32 = PrimitiveType("i32")
TYPE_I64 = PrimitiveType("i64")
TYPE_I128 = PrimitiveType("i128")
TYPE_F32 = PrimitiveType("f32")
TYPE_F64 = PrimitiveType("f64")
TYPE_BOOL = PrimitiveType("bool")
TYPE_STR = PrimitiveType("str")
TYPE_VOID = PrimitiveType("void")
TYPE_NIL = PrimitiveType("nil")
