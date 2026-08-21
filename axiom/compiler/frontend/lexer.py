"""
Axiom Lexer: High-speed lexical scanner for Axiom source code.
"""

from enum import Enum, auto
from dataclasses import dataclass
from typing import List, Optional
from .span import SourceLocation, Span


class TokenType(Enum):
    # Literals
    INT_LIT = auto()
    FLOAT_LIT = auto()
    STRING_LIT = auto()
    BOOL_LIT = auto()
    NIL = auto()
    IDENT = auto()

    # Keywords
    MODULE = auto()
    IMPORT = auto()
    PUB = auto()
    FN = auto()
    PURE = auto()
    LINEAR = auto()
    STRUCT = auto()
    ENUM = auto()
    TYPE = auto()
    TRAIT = auto()
    IMPL = auto()
    CIRCUIT = auto()
    INPUT = auto()
    PUBLIC = auto()
    PRIVATE = auto()
    CONSTRAINT = auto()
    LET = auto()
    MUT = auto()
    CONST = auto()
    IF = auto()
    ELSE = auto()
    MATCH = auto()
    FOR = auto()
    IN = auto()
    WHILE = auto()
    LOOP = auto()
    RETURN = auto()
    BREAK = auto()
    CONTINUE = auto()
    REQUIRES = auto()
    ENSURES = auto()
    INVARIANT = auto()
    PROVE = auto()
    ASSERT = auto()
    GRAD = auto()
    JVP = auto()
    VJP = auto()
    EFFECT = auto()
    HANDLE = auto()
    WITH = auto()
    CAPABILITY = auto()
    SELF_VAL = auto()   # self
    SELF_TYPE = auto()  # Self
    WHERE = auto()

    # Operators
    PLUS = auto()           # +
    MINUS = auto()          # -
    STAR = auto()           # *
    SLASH = auto()          # /
    PERCENT = auto()        # %
    AT = auto()             # @ (Tensor MatMul)
    EQ = auto()             # =
    EQ_EQ = auto()          # ==
    BANG = auto()           # !
    BANG_EQ = auto()        # !=
    LT = auto()             # <
    LT_EQ = auto()          # <=
    GT = auto()             # >
    GT_EQ = auto()          # >=
    AMP_AMP = auto()        # &&
    PIPE_PIPE = auto()      # ||
    AMP = auto()            # &
    PIPE = auto()           # |
    CARET = auto()          # ^
    SHL = auto()            # <<
    SHR = auto()            # >>
    PLUS_EQ = auto()        # +=
    MINUS_EQ = auto()       # -=
    STAR_EQ = auto()        # *=
    SLASH_EQ = auto()       # /=
    ARROW = auto()          # ->
    FAT_ARROW = auto()      # =>
    COLON_COLON = auto()    # ::
    DOT_DOT = auto()        # ..

    # Delimiters
    LPAREN = auto()         # (
    RPAREN = auto()         # )
    LBRACE = auto()         # {
    RBRACE = auto()         # }
    LBRACKET = auto()       # [
    RBRACKET = auto()       # ]
    COMMA = auto()          # ,
    SEMICOLON = auto()      # ;
    COLON = auto()          # :
    DOT = auto()            # .

    EOF = auto()


KEYWORDS = {
    "module": TokenType.MODULE,
    "import": TokenType.IMPORT,
    "pub": TokenType.PUB,
    "fn": TokenType.FN,
    "pure": TokenType.PURE,
    "linear": TokenType.LINEAR,
    "struct": TokenType.STRUCT,
    "enum": TokenType.ENUM,
    "type": TokenType.TYPE,
    "trait": TokenType.TRAIT,
    "impl": TokenType.IMPL,
    "circuit": TokenType.CIRCUIT,
    "input": TokenType.INPUT,
    "public": TokenType.PUBLIC,
    "private": TokenType.PRIVATE,
    "constraint": TokenType.CONSTRAINT,
    "let": TokenType.LET,
    "mut": TokenType.MUT,
    "const": TokenType.CONST,
    "if": TokenType.IF,
    "else": TokenType.ELSE,
    "match": TokenType.MATCH,
    "for": TokenType.FOR,
    "in": TokenType.IN,
    "while": TokenType.WHILE,
    "loop": TokenType.LOOP,
    "return": TokenType.RETURN,
    "break": TokenType.BREAK,
    "continue": TokenType.CONTINUE,
    "requires": TokenType.REQUIRES,
    "ensures": TokenType.ENSURES,
    "invariant": TokenType.INVARIANT,
    "prove": TokenType.PROVE,
    "assert": TokenType.ASSERT,
    "grad": TokenType.GRAD,
    "jvp": TokenType.JVP,
    "vjp": TokenType.VJP,
    "effect": TokenType.EFFECT,
    "handle": TokenType.HANDLE,
    "with": TokenType.WITH,
    "capability": TokenType.CAPABILITY,
    "self": TokenType.SELF_VAL,
    "Self": TokenType.SELF_TYPE,
    "where": TokenType.WHERE,
    "true": TokenType.BOOL_LIT,
    "false": TokenType.BOOL_LIT,
    "nil": TokenType.NIL,
}


@dataclass
class Token:
    type: TokenType
    value: any
    span: Span

    def __repr__(self) -> str:
        return f"Token({self.type.name}, {self.value!r}, {self.span.start})"


class LexerError(Exception):
    def __init__(self, message: str, span: Span):
        super().__init__(message)
        self.span = span
        self.message = message


class Lexer:
    def __init__(self, source: str, file_path: Optional[str] = None):
        self.source = source
        self.file_path = file_path
        self.length = len(source)
        self.index = 0
        self.line = 1
        self.column = 1

    def _peek(self, offset: int = 0) -> str:
        pos = self.index + offset
        if pos < self.length:
            return self.source[pos]
        return "\0"

    def _advance(self) -> str:
        ch = self._peek()
        self.index += 1
        if ch == "\n":
            self.line += 1
            self.column = 1
        else:
            self.column += 1
        return ch

    def _loc(self) -> SourceLocation:
        return SourceLocation(line=self.line, column=self.column, index=self.index)

    def _make_span(self, start: SourceLocation) -> Span:
        return Span(start=start, end=self._loc(), file_path=self.file_path)

    def _skip_whitespace_and_comments(self):
        while self.index < self.length:
            ch = self._peek()
            if ch in " \t\r\n":
                self._advance()
            elif ch == "/" and self._peek(1) == "/":
                # Line comment
                while self.index < self.length and self._peek() != "\n":
                    self._advance()
            elif ch == "/" and self._peek(1) == "*":
                # Block comment
                start_loc = self._loc()
                self._advance()
                self._advance()
                nested = 1
                while nested > 0 and self.index < self.length:
                    if self._peek() == "/" and self._peek(1) == "*":
                        nested += 1
                        self._advance()
                        self._advance()
                    elif self._peek() == "*" and self._peek(1) == "/":
                        nested -= 1
                        self._advance()
                        self._advance()
                    else:
                        self._advance()
                if nested > 0:
                    raise LexerError("Unterminated block comment", self._make_span(start_loc))
            else:
                break

    def tokenize(self) -> List[Token]:
        tokens: List[Token] = []
        while True:
            self._skip_whitespace_and_comments()
            if self.index >= self.length:
                loc = self._loc()
                tokens.append(Token(TokenType.EOF, None, Span(loc, loc, self.file_path)))
                break

            start_loc = self._loc()
            ch = self._peek()

            # Identifier or Keyword
            if ch.isalpha() or ch == "_":
                ident = ""
                while self._peek().isalnum() or self._peek() == "_":
                    ident += self._advance()
                span = self._make_span(start_loc)
                if ident in KEYWORDS:
                    tok_type = KEYWORDS[ident]
                    val = True if ident == "true" else (False if ident == "false" else (None if ident == "nil" else ident))
                    tokens.append(Token(tok_type, val, span))
                else:
                    tokens.append(Token(TokenType.IDENT, ident, span))
                continue

            # Numbers (Integers & Floats)
            if ch.isdigit():
                num_str = ""
                # Check hex or bin
                if ch == "0" and self._peek(1) in "xXbB":
                    num_str += self._advance()
                    num_str += self._advance()
                    while self._peek().isalnum() or self._peek() == "_":
                        num_str += self._advance()
                    span = self._make_span(start_loc)
                    clean = num_str.replace("_", "")
                    val = int(clean, 0)
                    tokens.append(Token(TokenType.INT_LIT, val, span))
                    continue

                is_float = False
                while self._peek().isdigit() or self._peek() == "_":
                    num_str += self._advance()

                if self._peek() == "." and self._peek(1).isdigit():
                    is_float = True
                    num_str += self._advance() # '.'
                    while self._peek().isdigit() or self._peek() == "_":
                        num_str += self._advance()

                if self._peek() in "eE":
                    is_float = True
                    num_str += self._advance()
                    if self._peek() in "+-":
                        num_str += self._advance()
                    while self._peek().isdigit() or self._peek() == "_":
                        num_str += self._advance()

                span = self._make_span(start_loc)
                clean = num_str.replace("_", "")
                if is_float:
                    tokens.append(Token(TokenType.FLOAT_LIT, float(clean), span))
                else:
                    tokens.append(Token(TokenType.INT_LIT, int(clean), span))
                continue

            # Strings
            if ch == '"':
                self._advance()
                s = ""
                while self.index < self.length and self._peek() != '"':
                    if self._peek() == "\\":
                        self._advance()
                        esc = self._advance()
                        escapes = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"', "0": "\0"}
                        s += escapes.get(esc, esc)
                    else:
                        s += self._advance()
                if self.index >= self.length:
                    raise LexerError("Unterminated string literal", self._make_span(start_loc))
                self._advance() # closing quote
                tokens.append(Token(TokenType.STRING_LIT, s, self._make_span(start_loc)))
                continue

            # Two-character operators
            two_ch = ch + self._peek(1)
            two_map = {
                "==": TokenType.EQ_EQ,
                "!=": TokenType.BANG_EQ,
                "<=": TokenType.LT_EQ,
                ">=": TokenType.GT_EQ,
                "&&": TokenType.AMP_AMP,
                "||": TokenType.PIPE_PIPE,
                "+=": TokenType.PLUS_EQ,
                "-=": TokenType.MINUS_EQ,
                "*=": TokenType.STAR_EQ,
                "/=": TokenType.SLASH_EQ,
                "->": TokenType.ARROW,
                "=>": TokenType.FAT_ARROW,
                "::": TokenType.COLON_COLON,
                "..": TokenType.DOT_DOT,
                "<<": TokenType.SHL,
                ">>": TokenType.SHR,
            }
            if two_ch in two_map:
                self._advance()
                self._advance()
                tokens.append(Token(two_map[two_ch], two_ch, self._make_span(start_loc)))
                continue

            # Single character operators & delimiters
            one_map = {
                "+": TokenType.PLUS,
                "-": TokenType.MINUS,
                "*": TokenType.STAR,
                "/": TokenType.SLASH,
                "%": TokenType.PERCENT,
                "@": TokenType.AT,
                "=": TokenType.EQ,
                "!": TokenType.BANG,
                "<": TokenType.LT,
                ">": TokenType.GT,
                "&": TokenType.AMP,
                "|": TokenType.PIPE,
                "^": TokenType.CARET,
                "(": TokenType.LPAREN,
                ")": TokenType.RPAREN,
                "{": TokenType.LBRACE,
                "}": TokenType.RBRACE,
                "[": TokenType.LBRACKET,
                "]": TokenType.RBRACKET,
                ",": TokenType.COMMA,
                ";": TokenType.SEMICOLON,
                ":": TokenType.COLON,
                ".": TokenType.DOT,
            }
            if ch in one_map:
                self._advance()
                tokens.append(Token(one_map[ch], ch, self._make_span(start_loc)))
                continue

            # Unknown character
            invalid_char = self._advance()
            raise LexerError(f"Unexpected character: {invalid_char!r}", self._make_span(start_loc))

        return tokens
