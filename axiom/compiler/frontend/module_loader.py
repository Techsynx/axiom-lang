"""
Axiom Multi-File Module Loader & Dependency Resolver.
Handles circular import detection, symbol importing, deduplication, and multi-file project resolution.
"""

import os
from typing import List, Dict, Set, Optional, Any
from .ast import (
    Program, ASTNode, ImportDecl, ModuleDecl, FunctionDecl,
    StructDecl, CircuitDecl, EffectDecl, TypeAliasDecl
)
from .span import Span
from .parser import parse_source, ParserError
from .lexer import LexerError


class ModuleError(Exception):
    def __init__(self, message: str, span: Span):
        super().__init__(message)
        self.message = message
        self.span = span


class ModuleLoader:
    def __init__(self, search_paths: Optional[List[str]] = None):
        self.search_paths = search_paths or ["."]
        self.loaded_modules: Dict[str, Program] = {}
        self.loading_stack: List[str] = []

    def _find_module_file(self, import_decl: ImportDecl, base_dir: str) -> str:
        """Resolves an ImportDecl path to an absolute file path on disk."""
        path_parts = import_decl.path
        if not path_parts:
            raise ModuleError("Empty import path", import_decl.span)

        first_part = path_parts[0]
        # Check if first_part is a direct relative/absolute filename (e.g. "math.ax" or "./sub/math.ax")
        candidates = []
        if first_part.endswith(".ax"):
            candidates.append(os.path.normpath(os.path.join(base_dir, first_part)))
            for sp in self.search_paths:
                candidates.append(os.path.normpath(os.path.join(sp, first_part)))
        else:
            # Component-based path: e.g. math -> math.ax, utils::helpers -> utils/helpers.ax
            rel_path = os.path.join(*path_parts) + ".ax"
            candidates.append(os.path.normpath(os.path.join(base_dir, rel_path)))
            # Also check mod.ax inside subdirectory (e.g. utils/helpers/mod.ax)
            mod_path = os.path.join(*path_parts, "mod.ax")
            candidates.append(os.path.normpath(os.path.join(base_dir, mod_path)))
            for sp in self.search_paths:
                candidates.append(os.path.normpath(os.path.join(sp, rel_path)))
                candidates.append(os.path.normpath(os.path.join(sp, mod_path)))

        for c in candidates:
            abs_path = os.path.abspath(c)
            if os.path.isfile(abs_path):
                return abs_path

        raise ModuleError(f"Module file for import '{'::'.join(path_parts)}' not found (searched: {candidates})", import_decl.span)

    def load_module_file(self, file_path: str, importing_span: Optional[Span] = None) -> Program:
        """Loads and parses a single module file, detecting circular dependencies."""
        abs_path = os.path.abspath(file_path)

        if abs_path in self.loading_stack:
            cycle_idx = self.loading_stack.index(abs_path)
            cycle_chain = self.loading_stack[cycle_idx:] + [abs_path]
            chain_str = " -> ".join(os.path.relpath(p) for p in cycle_chain)
            span = importing_span or Span.dummy(abs_path)
            raise ModuleError(f"Circular import detected: {chain_str}", span)

        if abs_path in self.loaded_modules:
            return self.loaded_modules[abs_path]

        if not os.path.isfile(abs_path):
            span = importing_span or Span.dummy(abs_path)
            raise ModuleError(f"File not found: '{file_path}'", span)

        with open(abs_path, "r", encoding="utf-8") as f:
            source = f.read()

        program = parse_source(source, abs_path)

        self.loading_stack.append(abs_path)
        try:
            # Recursively resolve dependencies of this module
            resolved_program = self._resolve_imports_recursive(program, os.path.dirname(abs_path))
            self.loaded_modules[abs_path] = resolved_program
            return resolved_program
        finally:
            self.loading_stack.pop()

    def _get_item_name(self, item: ASTNode) -> Optional[str]:
        if hasattr(item, "name"):
            return getattr(item, "name")
        return None

    def _resolve_imports_recursive(self, program: Program, base_dir: str) -> Program:
        """Resolves all imports within a program and returns a flattened, deduplicated Program AST."""
        merged_items: List[ASTNode] = []
        defined_symbols: Set[str] = set()

        for item in program.items:
            if isinstance(item, ImportDecl):
                target_file = self._find_module_file(item, base_dir)
                target_program = self.load_module_file(target_file, item.span)

                # Available symbols in target module
                target_symbols: Dict[str, ASTNode] = {}
                for t_item in target_program.items:
                    name = self._get_item_name(t_item)
                    if name:
                        target_symbols[name] = t_item

                if item.symbols:
                    # Validate all requested symbols exist
                    for sym in item.symbols:
                        if sym != "*":
                            if sym not in target_symbols:
                                raise ModuleError(
                                    f"Symbol '{sym}' not found in module '{os.path.basename(target_file)}'",
                                    item.span
                                )

                # Merge all items from target module into merged_items (with deduplication)
                for t_item in target_program.items:
                    name = self._get_item_name(t_item)
                    if name:
                        if name not in defined_symbols:
                            merged_items.append(t_item)
                            defined_symbols.add(name)
                    else:
                        merged_items.append(t_item)
            else:
                name = self._get_item_name(item)
                if name:
                    if name not in defined_symbols:
                        merged_items.append(item)
                        defined_symbols.add(name)
                else:
                    merged_items.append(item)

        return Program(program.span, merged_items)

    def resolve_program(self, root_program: Program, root_file_path: Optional[str] = None) -> Program:
        """Main entry point: resolves all imports starting from a root Program AST."""
        base_dir = os.path.dirname(os.path.abspath(root_file_path)) if root_file_path else os.getcwd()
        if root_file_path:
            abs_root = os.path.abspath(root_file_path)
            self.loading_stack = [abs_root]
            try:
                resolved = self._resolve_imports_recursive(root_program, base_dir)
                self.loaded_modules[abs_root] = resolved
                return resolved
            finally:
                self.loading_stack = []
        else:
            return self._resolve_imports_recursive(root_program, base_dir)
