"""
Tests for Zero-Knowledge Circuit Synthesis & R1CS Arithmetization.
"""

import pytest
from axiom.compiler.frontend.parser import parse_source
from axiom.compiler.ir.zk_circuit import ZKCircuitCompiler


def test_zk_r1cs_generation_and_witness_verification():
    src = """
    circuit SquarePlusSeven {
        input public commitment: u64;
        input private secret: u64;

        constraint {
            let hash = secret * secret + 7;
            assert(hash == commitment);
        }
    }
    """
    program = parse_source(src)
    circuit = program.items[0]
    compiler = ZKCircuitCompiler()
    artifact = compiler.compile_circuit(circuit)

    assert artifact["num_constraints"] >= 1
    assert "commitment" in artifact["public_inputs"]
    assert "secret" in artifact["private_inputs"]

    # Test valid witness: secret=5 => commitment = 5*5 + 7 = 32
    valid_witness = {"secret": 5, "commitment": 32}
    assert compiler.verify_witness(artifact, valid_witness) is True
