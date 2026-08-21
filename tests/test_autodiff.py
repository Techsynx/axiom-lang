"""
Tests for Automatic Differentiation Engine.
"""

import pytest
from axiom.compiler.frontend.parser import parse_source
from axiom.compiler.ir.autodiff import AutoDiffEngine
from axiom.compiler.backend.interpreter import AxiomInterpreter


def test_symbolic_polynomial_derivative():
    src = """
    pure fn poly(x: f64) -> f64 {
        x * x + 3.0 * x + 5.0
    }
    """
    program = parse_source(src)
    poly_fn = program.items[0]
    engine = AutoDiffEngine()
    grad_fn = engine.synthesize_grad_function(poly_fn, "x")

    assert grad_fn.name == "grad_poly"

    # Evaluate at x = 4.0: d/dx(x^2 + 3x + 5) = 2x + 3 => at x=4 is 11.0
    interpreter = AxiomInterpreter()
    res = interpreter.call_function(grad_fn, [4.0])
    assert abs(res - 11.0) < 1e-6
