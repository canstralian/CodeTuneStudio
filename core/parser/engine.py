import ast
import importlib
import importlib.util
import logging
from typing import Any

from .types import Language, ParseError, ParseResult

logger = logging.getLogger(__name__)

# Whether the optional ``pyjsparser`` dependency is importable. A fresh parser
# instance is created per invocation (see ``parse_javascript``) because
# ``pyjsparser.PyJsParser`` keeps mutable internal state (``self.index``,
# ``self.lineNumber``) and is therefore not safe to share across threads.
_has_pyjsparser = importlib.util.find_spec("pyjsparser") is not None


def detect_language(code: str, filename: str | None = None) -> Language:
    """
    Determine the programming language of a code snippet.

    Checks the filename extension first if provided, then applies code analysis heuristics.

    Parameters:
        filename (str | None): Optional filename to use for extension-based detection.

    Returns:
        Language: The detected language (PYTHON, JAVASCRIPT, BASH, or UNKNOWN).
    """
    if filename:
        if filename.endswith(".py"):
            return Language.PYTHON
        if filename.endswith((".js", ".jsx", ".ts", ".tsx")):
            return Language.JAVASCRIPT
        if filename.endswith(".sh"):
            return Language.BASH

    if code.startswith("#!"):
        first_line = code.splitlines()[0]
        if "python" in first_line:
            return Language.PYTHON
        if "node" in first_line:
            return Language.JAVASCRIPT
        return Language.BASH
    if "const " in code or "let " in code or "function " in code or " => " in code:
        return Language.JAVASCRIPT
    if "import {" in code or " from '" in code or ' from "' in code:
        return Language.JAVASCRIPT
    if "def " in code or any(
        line.startswith("import ") or (line.startswith("from ") and " import " in line)
        for line in code.splitlines()
    ):
        return Language.PYTHON

    return Language.UNKNOWN


def parse_python(code: str) -> ParseResult:
    """
    Parse Python source code into an abstract syntax tree.

    Returns:
        ParseResult: Parsed AST data on success; error details and success=False on failure.
    """
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        error = ParseError(
            message="Invalid Python syntax.",
            line=exc.lineno or 0,
            column=exc.offset or 0,
        )
        return ParseResult(
            language=Language.PYTHON,
            ast_data={},
            errors=[error],
            success=False,
        )
    except Exception:
        logger.exception("Python parser failed unexpectedly")
        error = ParseError("Unable to parse Python code.", 0, 0)
        return ParseResult(
            language=Language.PYTHON,
            ast_data={},
            errors=[error],
            success=False,
        )

    ast_data: dict[str, Any] = {"type": "Module", "body_count": len(tree.body)}
    return ParseResult(language=Language.PYTHON, ast_data=ast_data)


def parse_javascript(code: str) -> ParseResult:
    """
    Parse JavaScript code into an abstract syntax tree.

    Returns:
        ParseResult: The parsed AST on success, or error information if parsing fails or the parser dependency is unavailable.
    """
    if not _has_pyjsparser:
        return ParseResult(
            language=Language.JAVASCRIPT,
            ast_data={},
            errors=[ParseError("JavaScript parser dependency is not installed.", 0, 0)],
            success=False,
        )

    try:
        from pyjsparser import PyJsParser

        # Instantiate per call: PyJsParser is stateful and not thread-safe.
        ast_data = PyJsParser().parse(code)
    except SyntaxError:
        return ParseResult(
            language=Language.JAVASCRIPT,
            ast_data={},
            errors=[ParseError("Invalid JavaScript syntax.", 0, 0)],
            success=False,
        )
    except Exception:
        logger.exception("JavaScript parser failed unexpectedly")
        return ParseResult(
            language=Language.JAVASCRIPT,
            ast_data={},
            errors=[ParseError("Unable to parse JavaScript code.", 0, 0)],
            success=False,
        )

    return ParseResult(language=Language.JAVASCRIPT, ast_data=ast_data)


def parse_code(code: str, filename: str | None = None) -> ParseResult:
    """
    Detect the language of the given code and parse it accordingly.

    Parameters:
        code (str): Source code to parse.
        filename (str | None): Optional filename to improve language detection.

    Returns:
        ParseResult: Parsed result including detected language, AST metadata, errors (if any), and a success flag.
    """
    if not isinstance(code, str):
        return ParseResult(
            language=Language.UNKNOWN,
            ast_data={},
            errors=[ParseError("Input code must be a string.", 0, 0)],
            success=False,
        )
    if filename is not None and not isinstance(filename, str):
        return ParseResult(
            language=Language.UNKNOWN,
            ast_data={},
            errors=[ParseError("Filename must be a string when provided.", 0, 0)],
            success=False,
        )

    lang = detect_language(code, filename)

    if lang == Language.PYTHON:
        return parse_python(code)
    if lang == Language.JAVASCRIPT:
        return parse_javascript(code)

    return ParseResult(
        language=lang,
        ast_data={},
        errors=[ParseError(f"Parser for {lang.value} is not implemented.", 0, 0)],
        success=False,
    )
