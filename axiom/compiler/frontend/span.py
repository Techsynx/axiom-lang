"""
Source span tracking and compiler diagnostic rendering for Axiom.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class SourceLocation:
    line: int
    column: int
    index: int

    def __str__(self) -> str:
        return f"{self.line}:{self.column}"


@dataclass(frozen=True)
class Span:
    start: SourceLocation
    end: SourceLocation
    file_path: Optional[str] = None

    def format_diagnostic(self, source: str, message: str, level: str = "error") -> str:
        """Render a rustc/clang-style diagnostic with line snippets, arrows, and colors."""
        lines = source.splitlines()
        start_line = max(1, self.start.line)
        end_line = min(len(lines), self.end.line)

        level_color = {
            "error": "\033[1;31merror\033[0m",
            "warning": "\033[1;33mwarning\033[0m",
            "proof_failure": "\033[1;35mproof failure (SMT)\033[0m",
            "info": "\033[1;36minfo\033[0m",
        }.get(level, level)

        header = f"{level_color}: {message}\n"
        if self.file_path:
            header += f"  --> {self.file_path}:{self.start.line}:{self.start.column}\n"
        else:
            header += f"  --> input:{self.start.line}:{self.start.column}\n"

        lines_output = []
        for line_idx in range(start_line, end_line + 1):
            if 1 <= line_idx <= len(lines):
                line_content = lines[line_idx - 1]
                gutter = f"{line_idx:4d} | "
                lines_output.append(f"{gutter}{line_content}")

                # Underline the span
                col_start = self.start.column if line_idx == self.start.line else 1
                col_end = self.end.column if line_idx == self.end.line else len(line_content) + 1
                underline_len = max(1, col_end - col_start)
                padding = " " * (len(gutter) - 2 + col_start - 1)
                underline = "^" * underline_len
                lines_output.append(f"{padding} \033[1;31m{underline}\033[0m")

        return header + "\n".join(lines_output)
