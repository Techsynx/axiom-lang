"""
Axiom Parser: Robust recursive-descent and Pratt expression parser with contract & circuit support.
"""

from typing import List, Optional, Dict, Tuple, Any
from .span import Span, SourceLocation
from .lexer import Token, TokenType, Lexer, LexerError
from .ast import (
    ASTNode, Program, ModuleDecl, ImportDecl, FunctionDecl, FunctionParam,
    ContractClause, StructDecl, StructField, CircuitDecl, CircuitInput,
    EffectDecl, EffectOp, WithHandleStmt, TypeAliasDecl, TypeNode,
    PrimitiveTypeNode, TensorTypeNode, FieldTypeNode, CustomTypeNode,
    ArrayTypeNode, TupleTypeNode, Stmt, LetStmt, AssignStmt, ReturnStmt,
    ExprStmt, AssertStmt, ProveStmt, WhileStmt, ForStmt, BreakStmt, ContinueStmt, Block,
    Expr, LiteralExpr, IdentifierExpr, BinaryExpr, UnaryExpr,
    CallExpr, MemberExpr, IndexExpr, ArrayExpr, TupleExpr, GradExpr,
    StructInitExpr, IfExpr
)


class ParserError(Exception):
    def __init__(self, message: str, span: Span):
        super().__init__(message)
        self.span = span
        self.message = message


class Parser:
    def __init__(self, tokens: List[Token], source: str, file_path: Optional[str] = None):
        self.tokens = tokens
        self.source = source
        self.file_path = file_path
        self.pos = 0

    def _curr(self) -> Token:
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return self.tokens[-1]

    def _peek(self, offset: int = 1) -> Token:
        idx = self.pos + offset
        if idx < len(self.tokens):
            return self.tokens[idx]
        return self.tokens[-1]

    def _check(self, tok_type: TokenType) -> bool:
        return self._curr().type == tok_type

    def _advance(self) -> Token:
        tok = self._curr()
        if tok.type != TokenType.EOF:
            self.pos += 1
        return tok

    def _expect(self, tok_type: TokenType, error_msg: Optional[str] = None) -> Token:
        if self._check(tok_type):
            return self._advance()
        curr = self._curr()
        msg = error_msg or f"Expected {tok_type.name}, found '{curr.value}' ({curr.type.name})"
        raise ParserError(msg, curr.span)

    def _match(self, *tok_types: TokenType) -> Optional[Token]:
        for tt in tok_types:
            if self._check(tt):
                return self._advance()
        return None

    # =========================================================================
    # Program & Top-Level Declarations
    # =========================================================================

    def parse_program(self) -> Program:
        start_span = self._curr().span
        items: List[ASTNode] = []
        while not self._check(TokenType.EOF):
            items.append(self.parse_item())
        end_span = self._curr().span
        return Program(Span(start_span.start, end_span.end, self.file_path), items)

    def parse_item(self) -> ASTNode:
        curr = self._curr()
        if curr.type == TokenType.MODULE:
            return self.parse_module_decl()
        elif curr.type == TokenType.IMPORT:
            return self.parse_import_decl()
        elif curr.type == TokenType.TYPE:
            return self.parse_type_alias_decl()
        elif curr.type == TokenType.CIRCUIT:
            return self.parse_circuit_decl()
        elif curr.type == TokenType.EFFECT:
            return self.parse_effect_decl()
        elif curr.type in (TokenType.LINEAR, TokenType.STRUCT) or (curr.type == TokenType.PUB and self._peek().type in (TokenType.LINEAR, TokenType.STRUCT)):
            return self.parse_struct_decl()
        elif curr.type in (TokenType.PUB, TokenType.PURE, TokenType.FN):
            return self.parse_function_decl()
        else:
            raise ParserError(f"Unexpected top-level token: {curr.value} ({curr.type.name})", curr.span)

    def parse_module_decl(self) -> ModuleDecl:
        start = self._expect(TokenType.MODULE).span
        path = [self._expect(TokenType.IDENT, "Expected module name").value]
        while self._match(TokenType.COLON_COLON):
            path.append(self._expect(TokenType.IDENT, "Expected module path component").value)
        end = self._expect(TokenType.SEMICOLON, "Expected ';' after module declaration").span
        return ModuleDecl(Span(start.start, end.end, self.file_path), path)

    def parse_import_decl(self) -> ImportDecl:
        start = self._expect(TokenType.IMPORT).span
        if self._curr().type == TokenType.STRING_LIT:
            path = [self._advance().value]
        else:
            path = [self._expect(TokenType.IDENT, "Expected import path").value]
        symbols: List[str] = []

        while self._match(TokenType.COLON_COLON):
            if self._match(TokenType.LBRACE):
                # import std::crypto::{Field, BN254};
                while not self._check(TokenType.RBRACE):
                    symbols.append(self._expect(TokenType.IDENT, "Expected imported symbol").value)
                    if not self._match(TokenType.COMMA):
                        break
                self._expect(TokenType.RBRACE, "Expected '}' in import list")
                break
            elif self._match(TokenType.STAR):
                symbols.append("*")
                break
            else:
                path.append(self._expect(TokenType.IDENT, "Expected import path component").value)

        end = self._expect(TokenType.SEMICOLON, "Expected ';' after import").span
        return ImportDecl(Span(start.start, end.end, self.file_path), path, symbols)

    def parse_type_alias_decl(self) -> TypeAliasDecl:
        start = self._expect(TokenType.TYPE).span
        name = self._expect(TokenType.IDENT, "Expected type alias name").value
        self._expect(TokenType.EQ, "Expected '=' in type alias")
        base_type = self.parse_type()

        predicate: Optional[Expr] = None
        if self._match(TokenType.WHERE):
            predicate = self.parse_expression()

        end = self._expect(TokenType.SEMICOLON, "Expected ';' after type alias").span
        return TypeAliasDecl(Span(start.start, end.end, self.file_path), name, base_type, predicate)

    def parse_function_decl(self) -> FunctionDecl:
        start_tok = self._curr()
        is_pub = bool(self._match(TokenType.PUB))
        is_pure = bool(self._match(TokenType.PURE))
        self._expect(TokenType.FN, "Expected 'fn'")

        name = self._expect(TokenType.IDENT, "Expected function name").value
        generic_params = self._parse_optional_generic_params()

        self._expect(TokenType.LPAREN, "Expected '(' after function name")
        params: List[FunctionParam] = []
        while not self._check(TokenType.RPAREN):
            p_start = self._curr().span
            is_mut = bool(self._match(TokenType.MUT))
            p_name = self._expect(TokenType.IDENT, "Expected parameter name").value
            self._expect(TokenType.COLON, "Expected ':' after parameter name")
            p_type = self.parse_type()
            params.append(FunctionParam(Span(p_start.start, p_type.span.end, self.file_path), p_name, p_type, is_mut))
            if not self._match(TokenType.COMMA):
                break
        self._expect(TokenType.RPAREN, "Expected ')' after parameters")

        return_type: Optional[TypeNode] = None
        if self._match(TokenType.ARROW):
            return_type = self.parse_type()

        # Parse contracts (requires, ensures, invariant)
        contracts: List[ContractClause] = []
        while self._curr().type in (TokenType.REQUIRES, TokenType.ENSURES, TokenType.INVARIANT):
            c_tok = self._advance()
            kind = "requires" if c_tok.type == TokenType.REQUIRES else ("ensures" if c_tok.type == TokenType.ENSURES else "invariant")
            cond = self.parse_expression()
            contracts.append(ContractClause(Span(c_tok.span.start, cond.span.end, self.file_path), kind, cond))

        body: Optional[Block] = None
        if self._check(TokenType.LBRACE):
            body = self.parse_block()
        elif self._match(TokenType.SEMICOLON):
            body = None
        else:
            raise ParserError("Expected function body '{' or ';'", self._curr().span)

        end_loc = body.span.end if body else self._curr().span.end
        return FunctionDecl(
            Span(start_tok.span.start, end_loc, self.file_path),
            name, params, return_type, contracts, body, is_pub, is_pure, generic_params
        )

    def parse_struct_decl(self) -> StructDecl:
        start_tok = self._curr()
        is_pub = bool(self._match(TokenType.PUB))
        is_linear = bool(self._match(TokenType.LINEAR))
        self._expect(TokenType.STRUCT, "Expected 'struct'")

        name = self._expect(TokenType.IDENT, "Expected struct name").value
        generic_params = self._parse_optional_generic_params()

        self._expect(TokenType.LBRACE, "Expected '{' for struct fields")
        fields: List[StructField] = []
        while not self._check(TokenType.RBRACE):
            f_start = self._curr().span
            f_pub = bool(self._match(TokenType.PUB))
            f_name = self._expect(TokenType.IDENT, "Expected field name").value
            self._expect(TokenType.COLON, "Expected ':' after field name")
            f_type = self.parse_type()
            fields.append(StructField(Span(f_start.start, f_type.span.end, self.file_path), f_name, f_type, f_pub))
            self._match(TokenType.COMMA)
        end_span = self._expect(TokenType.RBRACE, "Expected '}' after struct fields").span

        return StructDecl(
            Span(start_tok.span.start, end_span.end, self.file_path),
            name, fields, is_linear, is_pub, generic_params
        )

    def parse_circuit_decl(self) -> CircuitDecl:
        start = self._expect(TokenType.CIRCUIT).span
        name = self._expect(TokenType.IDENT, "Expected circuit name").value
        self._expect(TokenType.LBRACE, "Expected '{' in circuit declaration")

        inputs: List[CircuitInput] = []
        constraints_body: Optional[Block] = None

        while not self._check(TokenType.RBRACE):
            if self._match(TokenType.INPUT):
                inp_start = self._curr().span
                is_public = bool(self._match(TokenType.PUBLIC))
                if not is_public:
                    self._expect(TokenType.PRIVATE, "Expected 'public' or 'private' after 'input'")
                inp_name = self._expect(TokenType.IDENT, "Expected input name").value
                self._expect(TokenType.COLON, "Expected ':'")
                inp_type = self.parse_type()
                self._expect(TokenType.SEMICOLON, "Expected ';' after circuit input")
                inputs.append(CircuitInput(Span(inp_start.start, inp_type.span.end, self.file_path), inp_name, inp_type, is_public))
            elif self._match(TokenType.CONSTRAINT):
                constraints_body = self.parse_block()
            else:
                raise ParserError(f"Unexpected token in circuit: {self._curr().value}", self._curr().span)

        end = self._expect(TokenType.RBRACE, "Expected '}'").span
        if not constraints_body:
            raise ParserError("Circuit missing 'constraint { ... }' block", Span(start.start, end.end, self.file_path))

        return CircuitDecl(Span(start.start, end.end, self.file_path), name, inputs, constraints_body)

    def parse_effect_decl(self) -> EffectDecl:
        start = self._expect(TokenType.EFFECT).span
        name = self._expect(TokenType.IDENT, "Expected effect name").value
        self._expect(TokenType.LBRACE, "Expected '{'")
        operations: List[EffectOp] = []

        while not self._check(TokenType.RBRACE):
            op_start = self._expect(TokenType.FN).span
            op_name = self._expect(TokenType.IDENT, "Expected effect operation name").value
            self._expect(TokenType.LPAREN, "Expected '('")
            params: List[FunctionParam] = []
            while not self._check(TokenType.RPAREN):
                p_name = self._expect(TokenType.IDENT, "Expected param name").value
                self._expect(TokenType.COLON, "Expected ':'")
                p_type = self.parse_type()
                params.append(FunctionParam(p_type.span, p_name, p_type))
                if not self._match(TokenType.COMMA):
                    break
            self._expect(TokenType.RPAREN, "Expected ')'")
            ret_type: Optional[TypeNode] = None
            if self._match(TokenType.ARROW):
                ret_type = self.parse_type()
            end_op = self._expect(TokenType.SEMICOLON, "Expected ';'").span
            operations.append(EffectOp(Span(op_start.start, end_op.end, self.file_path), op_name, params, ret_type))

        end = self._expect(TokenType.RBRACE, "Expected '}'").span
        return EffectDecl(Span(start.start, end.end, self.file_path), name, operations)

    def _parse_optional_generic_params(self) -> List[str]:
        if not self._match(TokenType.LT):
            return []
        params = []
        while not self._check(TokenType.GT):
            if self._match(TokenType.CONST):
                c_name = self._expect(TokenType.IDENT, "Expected const generic identifier").value
                self._expect(TokenType.COLON, "Expected ':'")
                self.parse_type()
                params.append(f"const {c_name}")
            else:
                params.append(self._expect(TokenType.IDENT, "Expected generic identifier").value)
            if not self._match(TokenType.COMMA):
                break
        self._expect(TokenType.GT, "Expected '>'")
        return params

    # =========================================================================
    # Type Expressions
    # =========================================================================

    def parse_type(self) -> TypeNode:
        curr = self._curr()
        start_loc = curr.span.start

        if curr.value in ("u8", "u16", "u32", "u64", "u128", "i8", "i16", "i32", "i64", "i128", "f32", "f64", "bool", "str", "char"):
            self._advance()
            return PrimitiveTypeNode(Span(start_loc, curr.span.end, self.file_path), curr.value)

        if curr.value == "Tensor":
            self._advance()
            self._expect(TokenType.LT, "Expected '<' after Tensor")
            elem_type = self.parse_type()
            self._expect(TokenType.COMMA, "Expected ',' in Tensor type")
            self._expect(TokenType.LBRACKET, "Expected '[' for tensor dimensions")
            dims: List[str] = []
            while not self._check(TokenType.RBRACKET):
                tok = self._curr()
                dims.append(str(tok.value))
                self._advance()
                if not self._match(TokenType.COMMA):
                    break
            self._expect(TokenType.RBRACKET, "Expected ']'")
            end = self._expect(TokenType.GT, "Expected '>'").span
            return TensorTypeNode(Span(start_loc, end.end, self.file_path), elem_type, dims)

        if curr.value == "Field":
            self._advance()
            self._expect(TokenType.LT, "Expected '<' after Field")
            curve_name = self._expect(TokenType.IDENT, "Expected field/curve identifier").value
            end = self._expect(TokenType.GT, "Expected '>'").span
            return FieldTypeNode(Span(start_loc, end.end, self.file_path), curve_name)

        if curr.type == TokenType.LBRACKET:
            self._advance()
            elem_type = self.parse_type()
            self._expect(TokenType.SEMICOLON, "Expected ';' in array type [T; N]")
            length = self._expect(TokenType.INT_LIT, "Expected integer array length").value
            end = self._expect(TokenType.RBRACKET, "Expected ']'").span
            return ArrayTypeNode(Span(start_loc, end.end, self.file_path), elem_type, length)

        if curr.type == TokenType.LPAREN:
            self._advance()
            types: List[TypeNode] = []
            while not self._check(TokenType.RPAREN):
                types.append(self.parse_type())
                if not self._match(TokenType.COMMA):
                    break
            end = self._expect(TokenType.RPAREN, "Expected ')'").span
            return TupleTypeNode(Span(start_loc, end.end, self.file_path), types)

        if curr.type in (TokenType.IDENT, TokenType.SELF_TYPE):
            name = self._advance().value
            args: List[TypeNode] = []
            if self._match(TokenType.LT):
                while not self._check(TokenType.GT):
                    args.append(self.parse_type())
                    if not self._match(TokenType.COMMA):
                        break
                end = self._expect(TokenType.GT, "Expected '>'").span
            else:
                end = curr.span
            return CustomTypeNode(Span(start_loc, end.end, self.file_path), name, args)

        raise ParserError(f"Unexpected token in type: {curr.value}", curr.span)

    # =========================================================================
    # Statements & Blocks
    # =========================================================================

    def parse_block(self) -> Block:
        start = self._expect(TokenType.LBRACE).span
        statements: List[Stmt] = []
        result_expr: Optional[Expr] = None

        while not self._check(TokenType.RBRACE) and not self._check(TokenType.EOF):
            stmt, is_trailing_expr = self.parse_statement_or_trailing_expr()
            if is_trailing_expr:
                result_expr = stmt
                break
            statements.append(stmt)

        end = self._expect(TokenType.RBRACE, "Expected '}'").span
        return Block(Span(start.start, end.end, self.file_path), statements, result_expr)

    def parse_statement_or_trailing_expr(self) -> Tuple[Any, bool]:
        curr = self._curr()
        if curr.type == TokenType.LET:
            return self.parse_let_stmt(), False
        elif curr.type == TokenType.RETURN:
            return self.parse_return_stmt(), False
        elif curr.type == TokenType.ASSERT:
            return self.parse_assert_stmt(), False
        elif curr.type == TokenType.PROVE:
            return self.parse_prove_stmt(), False
        elif curr.type == TokenType.WHILE:
            return self.parse_while_stmt(), False
        elif curr.type == TokenType.FOR:
            return self.parse_for_stmt(), False
        elif curr.type == TokenType.BREAK:
            start = self._advance().span
            end = self._expect(TokenType.SEMICOLON, "Expected ';' after break").span
            return BreakStmt(Span(start.start, end.end, self.file_path)), False
        elif curr.type == TokenType.CONTINUE:
            start = self._advance().span
            end = self._expect(TokenType.SEMICOLON, "Expected ';' after continue").span
            return ContinueStmt(Span(start.start, end.end, self.file_path)), False
        elif curr.type == TokenType.WITH:
            return self.parse_with_stmt(), False
        else:
            expr = self.parse_expression()
            # Check for assignment
            if self._curr().type in (TokenType.EQ, TokenType.PLUS_EQ, TokenType.MINUS_EQ, TokenType.STAR_EQ, TokenType.SLASH_EQ):
                op_tok = self._advance()
                val = self.parse_expression()
                end = self._expect(TokenType.SEMICOLON, "Expected ';' after assignment").span
                return AssignStmt(Span(expr.span.start, end.end, self.file_path), expr, op_tok.value, val), False

            if self._match(TokenType.SEMICOLON):
                return ExprStmt(Span(expr.span.start, self._curr().span.end, self.file_path), expr), False

            if isinstance(expr, IfExpr):
                return ExprStmt(expr.span, expr), False

            if self._check(TokenType.RBRACE):
                return expr, True

            end = self._expect(TokenType.SEMICOLON, "Expected ';' after statement").span
            return ExprStmt(Span(expr.span.start, end.end, self.file_path), expr), False

    def parse_let_stmt(self) -> LetStmt:
        start = self._expect(TokenType.LET).span
        is_mut = bool(self._match(TokenType.MUT))
        name = self._expect(TokenType.IDENT, "Expected variable name").value

        type_ann: Optional[TypeNode] = None
        if self._match(TokenType.COLON):
            type_ann = self.parse_type()

        init: Optional[Expr] = None
        if self._match(TokenType.EQ):
            init = self.parse_expression()

        end = self._expect(TokenType.SEMICOLON, "Expected ';' after let statement").span
        return LetStmt(Span(start.start, end.end, self.file_path), name, type_ann, is_mut, init)

    def parse_return_stmt(self) -> ReturnStmt:
        start = self._expect(TokenType.RETURN).span
        val: Optional[Expr] = None
        if not self._check(TokenType.SEMICOLON):
            val = self.parse_expression()
        end = self._expect(TokenType.SEMICOLON, "Expected ';' after return").span
        return ReturnStmt(Span(start.start, end.end, self.file_path), val)

    def parse_assert_stmt(self) -> AssertStmt:
        start = self._expect(TokenType.ASSERT).span
        self._expect(TokenType.LPAREN, "Expected '(' after assert")
        cond = self.parse_expression()
        msg: Optional[str] = None
        if self._match(TokenType.COMMA):
            msg = self._expect(TokenType.STRING_LIT, "Expected string literal for assert message").value
        self._expect(TokenType.RPAREN, "Expected ')'")
        end = self._expect(TokenType.SEMICOLON, "Expected ';'").span
        return AssertStmt(Span(start.start, end.end, self.file_path), cond, msg)

    def parse_prove_stmt(self) -> ProveStmt:
        start = self._expect(TokenType.PROVE).span
        self._expect(TokenType.LBRACE, "Expected '{' after prove")
        invariants: List[Expr] = []
        while not self._check(TokenType.RBRACE):
            invariants.append(self.parse_expression())
            self._match(TokenType.SEMICOLON)
        end = self._expect(TokenType.RBRACE, "Expected '}'").span
        return ProveStmt(Span(start.start, end.end, self.file_path), invariants)

    def parse_while_stmt(self) -> WhileStmt:
        start = self._expect(TokenType.WHILE).span
        cond = self.parse_expression()
        body = self.parse_block()
        return WhileStmt(Span(start.start, body.span.end, self.file_path), cond, body)

    def parse_for_stmt(self) -> ForStmt:
        start = self._expect(TokenType.FOR).span
        var_name = self._expect(TokenType.IDENT, "Expected loop variable name").value
        self._expect(TokenType.IN, "Expected 'in'")
        start_expr = self.parse_expression()
        self._expect(TokenType.DOT_DOT, "Expected '..' in range")
        end_expr = self.parse_expression()
        body = self.parse_block()
        return ForStmt(Span(start.start, body.span.end, self.file_path), var_name, start_expr, end_expr, body)

    def parse_with_stmt(self) -> WithHandleStmt:
        start = self._expect(TokenType.WITH).span
        self._expect(TokenType.HANDLE, "Expected 'handle'")
        effect_name = self._expect(TokenType.IDENT, "Expected effect name").value
        self._expect(TokenType.LBRACE, "Expected '{'")
        handlers: List[FunctionDecl] = []
        while not self._check(TokenType.RBRACE):
            handlers.append(self.parse_function_decl())
        self._expect(TokenType.RBRACE, "Expected '}'")
        self._expect(TokenType.IN, "Expected 'in'")
        body = self.parse_block()
        return WithHandleStmt(Span(start.start, body.span.end, self.file_path), effect_name, handlers, body)

    def _is_expr_start(self) -> bool:
        tt = self._curr().type
        return tt in (
            TokenType.INT_LIT, TokenType.FLOAT_LIT, TokenType.STRING_LIT, TokenType.BOOL_LIT,
            TokenType.NIL, TokenType.IDENT, TokenType.SELF_VAL, TokenType.LPAREN,
            TokenType.LBRACKET, TokenType.LBRACE, TokenType.BANG, TokenType.MINUS,
            TokenType.AMP, TokenType.GRAD, TokenType.IF
        )

    # =========================================================================
    # Expressions (Pratt Operator-Precedence Parsing)
    # =========================================================================

    def parse_expression(self) -> Expr:
        return self._parse_binary_expr(0)

    # Precedence table
    PRECEDENCE = {
        TokenType.PIPE_PIPE: 1,
        TokenType.AMP_AMP: 2,
        TokenType.PIPE: 3,
        TokenType.CARET: 4,
        TokenType.AMP: 5,
        TokenType.EQ_EQ: 6,
        TokenType.BANG_EQ: 6,
        TokenType.LT: 7,
        TokenType.LT_EQ: 7,
        TokenType.GT: 7,
        TokenType.GT_EQ: 7,
        TokenType.SHL: 8,
        TokenType.SHR: 8,
        TokenType.PLUS: 9,
        TokenType.MINUS: 9,
        TokenType.STAR: 10,
        TokenType.SLASH: 10,
        TokenType.PERCENT: 10,
        TokenType.AT: 10,       # Matrix / Tensor multiplication
    }

    def _parse_binary_expr(self, min_prec: int) -> Expr:
        left = self._parse_unary_expr()

        while True:
            curr_type = self._curr().type
            if curr_type not in self.PRECEDENCE:
                break
            prec = self.PRECEDENCE[curr_type]
            if prec < min_prec:
                break

            op_tok = self._advance()
            right = self._parse_binary_expr(prec + 1)
            span = Span(left.span.start, right.span.end, self.file_path)
            left = BinaryExpr(span, left, str(op_tok.value), right)

        return left

    def _parse_unary_expr(self) -> Expr:
        curr = self._curr()
        if curr.type in (TokenType.BANG, TokenType.MINUS, TokenType.AMP):
            op_tok = self._advance()
            operand = self._parse_unary_expr()
            return UnaryExpr(Span(op_tok.span.start, operand.span.end, self.file_path), str(op_tok.value), operand)
        return self._parse_postfix_expr()

    def _parse_postfix_expr(self) -> Expr:
        expr = self._parse_primary_expr()

        while True:
            if self._match(TokenType.LPAREN):
                # Call expression: f(a, b)
                args: List[Expr] = []
                while not self._check(TokenType.RPAREN):
                    args.append(self.parse_expression())
                    if not self._match(TokenType.COMMA):
                        break
                end = self._expect(TokenType.RPAREN, "Expected ')'").span
                expr = CallExpr(Span(expr.span.start, end.end, self.file_path), expr, args)
            elif self._match(TokenType.DOT):
                # Member access: obj.field
                member_name = self._expect(TokenType.IDENT, "Expected field or method name").value
                expr = MemberExpr(Span(expr.span.start, self._curr().span.end, self.file_path), expr, member_name)
            elif self._match(TokenType.COLON_COLON):
                # Static / Effect / Module member access: Module::member
                member_name = self._expect(TokenType.IDENT, "Expected identifier after '::'").value
                expr = MemberExpr(Span(expr.span.start, self._curr().span.end, self.file_path), expr, member_name)
            elif self._match(TokenType.LBRACKET):
                # Indexing: arr[i]
                idx = self.parse_expression()
                end = self._expect(TokenType.RBRACKET, "Expected ']'").span
                expr = IndexExpr(Span(expr.span.start, end.end, self.file_path), expr, idx)
            else:
                break

        return expr

    def _parse_primary_expr(self) -> Expr:
        curr = self._curr()

        # Literals
        if curr.type == TokenType.INT_LIT:
            self._advance()
            return LiteralExpr(curr.span, curr.value, "int")
        elif curr.type == TokenType.FLOAT_LIT:
            self._advance()
            return LiteralExpr(curr.span, curr.value, "float")
        elif curr.type == TokenType.STRING_LIT:
            self._advance()
            return LiteralExpr(curr.span, curr.value, "str")
        elif curr.type == TokenType.BOOL_LIT:
            self._advance()
            return LiteralExpr(curr.span, curr.value, "bool")
        elif curr.type == TokenType.NIL:
            self._advance()
            return LiteralExpr(curr.span, None, "nil")

        # Grad primitive: grad(f)
        if curr.type == TokenType.GRAD:
            start = self._advance().span
            self._expect(TokenType.LPAREN, "Expected '(' after 'grad'")
            target = self.parse_expression()
            end = self._expect(TokenType.RPAREN, "Expected ')'").span
            return GradExpr(Span(start.start, end.end, self.file_path), target)

        # If expression: if cond { ... } else { ... }
        if curr.type == TokenType.IF:
            start = self._advance().span
            cond = self.parse_expression()
            then_b = self.parse_block()
            else_b = None
            if self._match(TokenType.ELSE):
                if self._check(TokenType.IF):
                    else_b = self._parse_primary_expr()
                else:
                    else_b = self.parse_block()
            end_loc = else_b.span.end if else_b else then_b.span.end
            return IfExpr(Span(start.start, end_loc, self.file_path), cond, then_b, else_b)

        # Identifier or Struct Instantiation
        if curr.type in (TokenType.IDENT, TokenType.SELF_VAL):
            ident_tok = self._advance()
            # Check if this is a struct initializer: StructName { field: val, ... }
            if self._check(TokenType.LBRACE) and self._peek_is_struct_init():
                self._expect(TokenType.LBRACE)
                fields: Dict[str, Expr] = {}
                while not self._check(TokenType.RBRACE):
                    f_name = self._expect(TokenType.IDENT, "Expected field name").value
                    self._expect(TokenType.COLON, "Expected ':' after field name")
                    f_val = self.parse_expression()
                    fields[f_name] = f_val
                    self._match(TokenType.COMMA)
                end = self._expect(TokenType.RBRACE, "Expected '}'").span
                return StructInitExpr(Span(ident_tok.span.start, end.end, self.file_path), ident_tok.value, fields)
            return IdentifierExpr(ident_tok.span, ident_tok.value)

        # Parenthesized or Tuple
        if curr.type == TokenType.LPAREN:
            start = self._advance().span
            if self._match(TokenType.RPAREN):
                return TupleExpr(Span(start.start, self._curr().span.end, self.file_path), [])
            first = self.parse_expression()
            if self._match(TokenType.COMMA):
                elements = [first]
                while not self._check(TokenType.RPAREN):
                    elements.append(self.parse_expression())
                    if not self._match(TokenType.COMMA):
                        break
                end = self._expect(TokenType.RPAREN, "Expected ')'").span
                return TupleExpr(Span(start.start, end.end, self.file_path), elements)
            self._expect(TokenType.RPAREN, "Expected ')'")
            return first

        # Array literal: [1, 2, 3]
        if curr.type == TokenType.LBRACKET:
            start = self._advance().span
            elements: List[Expr] = []
            while not self._check(TokenType.RBRACKET):
                elements.append(self.parse_expression())
                if not self._match(TokenType.COMMA):
                    break
            end = self._expect(TokenType.RBRACKET, "Expected ']'").span
            return ArrayExpr(Span(start.start, end.end, self.file_path), elements)

        # Block expression: { stmt; expr }
        if curr.type == TokenType.LBRACE:
            return self.parse_block()

        raise ParserError(f"Unexpected token in expression: {curr.value} ({curr.type.name})", curr.span)

    def _peek_is_struct_init(self) -> bool:
        # Check if next tokens are { ident : ... }
        if self.pos + 2 < len(self.tokens):
            return self.tokens[self.pos].type == TokenType.LBRACE and \
                   self.tokens[self.pos + 1].type == TokenType.IDENT and \
                   self.tokens[self.pos + 2].type == TokenType.COLON
        return False


def parse_source(source: str, file_path: Optional[str] = None) -> Program:
    """Convenience helper to tokenize and parse source into an AST Program."""
    lexer = Lexer(source, file_path)
    tokens = lexer.tokenize()
    parser = Parser(tokens, source, file_path)
    return parser.parse_program()
