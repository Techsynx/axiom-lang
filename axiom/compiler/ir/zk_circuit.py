"""
Axiom Zero-Knowledge Circuit Synthesizer: R1CS & PlonKish Arithmetization Engine.
"""

from dataclasses import dataclass
from typing import List, Dict, Tuple, Any, Optional
import json
from ..frontend.ast import (
    CircuitDecl, CircuitInput, Block, Stmt, AssertStmt, ExprStmt, LetStmt,
    Expr, LiteralExpr, IdentifierExpr, BinaryExpr
)


@dataclass
class R1CSConstraint:
    """A single Rank-1 Constraint: (A · w) * (B · w) = (C · w)"""
    a: Dict[str, int]  # variable_name -> coefficient
    b: Dict[str, int]
    c: Dict[str, int]

    def to_dict(self) -> Dict[str, Any]:
        return {"A": self.a, "B": self.b, "C": self.c}


class ZKCircuitCompiler:
    """Compiles high-level Axiom circuits into R1CS constraint systems."""

    def __init__(self):
        self.variables: List[str] = ["~one"]  # Standard constant 1 witness at index 0
        self.public_inputs: List[str] = []
        self.private_inputs: List[str] = []
        self.constraints: List[R1CSConstraint] = []
        self.var_aliases: Dict[str, str] = {}
        self.aux_var_counter = 0

    def _new_aux_var(self) -> str:
        self.aux_var_counter += 1
        name = f"~v{self.aux_var_counter}"
        self.variables.append(name)
        return name

    def compile_circuit(self, circuit: CircuitDecl) -> Dict[str, Any]:
        self.variables = ["~one"]
        self.public_inputs = []
        self.private_inputs = []
        self.constraints = []
        self.var_aliases = {}
        self.aux_var_counter = 0

        # Register inputs
        for inp in circuit.inputs:
            self.variables.append(inp.name)
            if inp.is_public:
                self.public_inputs.append(inp.name)
            else:
                self.private_inputs.append(inp.name)

        # Process statements in constraint block
        for stmt in circuit.constraints_body.statements:
            if isinstance(stmt, LetStmt):
                if stmt.init:
                    val_var = self._flatten_expr(stmt.init)
                    self.var_aliases[stmt.name] = val_var
            elif isinstance(stmt, AssertStmt):
                self._process_assert(stmt.condition)
            elif isinstance(stmt, ExprStmt):
                self._process_expr_constraint(stmt.expr)

        return {
            "circuit_name": circuit.name,
            "curve": "BN254",
            "num_variables": len(self.variables),
            "num_constraints": len(self.constraints),
            "public_inputs": self.public_inputs,
            "private_inputs": self.private_inputs,
            "variables": self.variables,
            "constraints": [c.to_dict() for c in self.constraints]
        }

    def _process_assert(self, cond: Expr):
        if isinstance(cond, BinaryExpr) and cond.op == "==":
            l_var = self._flatten_expr(cond.left)
            r_var = self._flatten_expr(cond.right)
            # R1CS gate: (l_var) * 1 = (r_var)
            self.constraints.append(R1CSConstraint(
                a={l_var: 1},
                b={"~one": 1},
                c={r_var: 1}
            ))

    def _process_expr_constraint(self, expr: Expr):
        if isinstance(expr, BinaryExpr) and expr.op == "==":
            self._process_assert(expr)

    def _flatten_expr(self, expr: Expr) -> str:
        """Flatten nested expressions by introducing auxiliary variables if needed."""
        if isinstance(expr, LiteralExpr):
            aux = self._new_aux_var()
            val = int(expr.value) if expr.lit_type == "int" else 1
            # (val * ~one) * 1 = aux
            self.constraints.append(R1CSConstraint(
                a={"~one": val},
                b={"~one": 1},
                c={aux: 1}
            ))
            return aux

        if isinstance(expr, IdentifierExpr):
            if expr.name in self.var_aliases:
                return self.var_aliases[expr.name]
            return expr.name

        if isinstance(expr, BinaryExpr):
            left_v = self._flatten_expr(expr.left)
            right_v = self._flatten_expr(expr.right)
            aux = self._new_aux_var()

            if expr.op == "*":
                # Multiplicative gate: (left_v) * (right_v) = aux
                self.constraints.append(R1CSConstraint(
                    a={left_v: 1},
                    b={right_v: 1},
                    c={aux: 1}
                ))
            elif expr.op == "+":
                # Additive gate: (left_v + right_v) * 1 = aux
                self.constraints.append(R1CSConstraint(
                    a={left_v: 1, right_v: 1},
                    b={"~one": 1},
                    c={aux: 1}
                ))
            elif expr.op == "-":
                # Subtractive gate: (left_v - right_v) * 1 = aux
                self.constraints.append(R1CSConstraint(
                    a={left_v: 1, right_v: -1},
                    b={"~one": 1},
                    c={aux: 1}
                ))
            return aux

        return "~one"

    def verify_witness(self, circuit_artifact: Dict[str, Any], witness_inputs: Dict[str, int]) -> bool:
        """Verify that a set of concrete input values satisfies all R1CS constraints."""
        witness: Dict[str, int] = {"~one": 1}
        witness.update(witness_inputs)

        # Forward evaluate all auxiliary variable constraints
        for c in circuit_artifact["constraints"]:
            # Evaluate A and B
            val_a = sum(witness.get(var, 0) * coeff for var, coeff in c["A"].items())
            val_b = sum(witness.get(var, 0) * coeff for var, coeff in c["B"].items())
            prod = val_a * val_b

            # If C is a single unresolved variable (e.g. aux var), assign it
            c_vars = list(c["C"].keys())
            if len(c_vars) == 1 and c_vars[0] not in witness:
                coeff = c["C"][c_vars[0]]
                if coeff != 0:
                    witness[c_vars[0]] = prod // coeff

            val_c = sum(witness.get(var, 0) * coeff for var, coeff in c["C"].items())
            if (val_a * val_b) != val_c:
                return False

        return True
