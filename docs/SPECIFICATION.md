# The Axiom Programming Language: Formal Specification
Version: 1.0.0-Alpha
Architecture: Mathematical Verification, Differentiable Tensors, Linear Assets & Algebraic Effects

---

## 1. Introduction

**Axiom** is a statically-typed, multi-paradigm systems programming language engineered for mathematical rigor, deterministic execution, and ultra-high performance across four core domains:
1. **AI / Deep Learning & Scientific Computing**: Static tensor calculus, shape invariance, compile-time autodiff.
2. **Blockchain & Cryptography**: Linear asset semantics, constant-time modular arithmetic, native Zero-Knowledge circuit compilation.
3. **Cybersecurity & Systems Engineering**: Memory safety without GC pauses, capability-based security sandbox, built-in SMT formal verification.
4. **Cloud & High-Throughput Web**: Structured concurrency, algebraic effects (no async/await color split), zero cold-start execution.

---

## 2. Lexical Grammar & Token Conventions

### 2.1 Keywords
```
module      import      pub         fn          pure        linear
struct      enum        type        trait       impl        circuit
let         mut         const       if          else        match
for         in          while       loop        return      break
continue    requires    ensures     invariant   prove       assert
grad        jvp         vjp         effect      handle      with
capability  self        Self        true        false       nil
```

### 2.2 Types
* **Scalar Primitives**: `u8`, `u16`, `u32`, `u64`, `u128`, `i8`, `i16`, `i32`, `i64`, `i128`, `f32`, `f64`, `bool`, `char`, `str`
* **Cryptographic Field Types**: `Field<BN254>`, `Field<BLS12_381>`, `Field<Goldilocks>`, `Field<P>`
* **Tensor Types**: `Tensor<T, [Dim1, Dim2, ...]>` with compile-time const generics
* **Linear Types**: `linear struct Name { ... }` (guaranteed single-use/consumption, no silent drop, no cloning)
* **Refinement Types**: `type T = BaseType where predicate(self)`

---

## 3. Formal Invariants & Contract System

Axiom incorporates Hoare logic directly into function signatures:

```axiom
pure fn safe_divide(numerator: u64, denominator: u64) -> u64
    requires denominator > 0
    ensures result * denominator <= numerator
{
    numerator / denominator
}
```

The Axiom compiler passes all `requires`, `ensures`, and `invariant` conditions to an integrated SMT theorem prover (e.g. Z3). Functions that violate preconditions or fail to guarantee postconditions cause **compile-time proof errors**.

---

## 4. Differentiable Programming & Tensor Calculus

Tensors are first-class primitives with statically verified shape dimensions:

```axiom
fn linear_layer<const B: usize, const IN: usize, const OUT: usize>(
    x: Tensor<f32, [B, IN]>,
    w: Tensor<f32, [IN, OUT]>,
    b: Tensor<f32, [OUT]>
) -> Tensor<f32, [B, OUT]> {
    (x @ w) + b
}

// Higher-order Automatic Differentiation:
fn loss_function(w: Tensor<f32, [10, 1]>, x: Tensor<f32, [10, 1]>, y: f32) -> f32 {
    let pred = (x.transpose() @ w).sum();
    (pred - y) * (pred - y)
}

// Compute gradients at compile-time:
let grad_fn = grad(loss_function);
let dW = grad_fn(weights, inputs, target);
```

---

## 5. Zero-Knowledge Circuit Synthesis

Axiom circuits can be compiled to native machine code or directly arithmetized into R1CS / PlonKish gates:

```axiom
circuit MerkleMembershipVerifier {
    input public root: Field<BN254>;
    input private leaf: Field<BN254>;
    input private path: [Field<BN254>; 32];
    input private indices: [bool; 32];

    constraint {
        let mut current = leaf;
        for i in 0..32 {
            let (l, r) = if indices[i] { (path[i], current) } else { (current, path[i]) };
            current = Poseidon::hash2(l, r);
        }
        assert(current == root);
    }
}
```

---

## 6. Linear Asset & Resource Semantics

To prevent reentrancy, double-spending, and memory leaks, `linear` structs must be consumed exactly once:

```axiom
linear struct Coin {
    value: u64,
    id: u128,
}

fn transfer(c: Coin, recipient: Address) {
    // c is consumed and moved to recipient; cannot be used again
    ledger::credit(recipient, c);
}
```
Attempting to discard `c` or use `c` twice triggers an immediate compile-time ownership violation error.

---

## 7. Algebraic Effects & Capabilities

Axiom eliminates function coloring. Any side effect is governed by an effect handler:

```axiom
effect Network {
    fn get(url: str) -> str;
}

fn fetch_price(feed_url: str) -> str {
    Network::get(feed_url)
}

fn main() {
    with handle Network {
        fn get(url: str) -> str {
            // Mock or real I/O provider
            "100.50"
        }
    } in {
        let price = fetch_price("https://api.oracle.org/btc");
    }
}
```
