import sys
import os

from antlr4 import CommonTokenStream, InputStream
from antlr4.error.ErrorListener import ErrorListener

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'parsers', 'python3'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'parsers', 'java'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'parsers', 'javascript'))


SUPPORTED_LANGUAGES = {'python', 'java', 'javascript'}


class SyntaxErrorCollector(ErrorListener):
    def __init__(self):
        super().__init__()
        self.errors = []

    def syntaxError(self, recognizer, offendingSymbol, line, column, msg, e):
        self.errors.append({
            'line': line,
            'column': column,
            'message': msg
        })


def validate_syntax(code, language):
    language = language.lower()
    if language not in SUPPORTED_LANGUAGES:
        return {
            'supported': False,
            'valid': None,
            'errors': [],
            'message': f'Syntax validation not available for {language}'
        }

    if language == 'python':
        return _validate_python(code)
    elif language == 'javascript':
        return _validate_javascript(code)
    elif language == 'java':
        return _validate_java(code)

    return {'supported': False, 'valid': None, 'errors': [], 'message': 'Unknown language'}


def _validate_python(code):
    try:
        from Python3Lexer import Python3Lexer
        from Python3Parser import Python3Parser

        error_listener = SyntaxErrorCollector()
        normalized = code if code.endswith('\n') else code + '\n'
        input_stream = InputStream(normalized)
        lexer = Python3Lexer(input_stream)
        lexer.removeErrorListeners()
        lexer.addErrorListener(error_listener)
        stream = CommonTokenStream(lexer)
        parser = Python3Parser(stream)
        parser.removeErrorListeners()
        parser.addErrorListener(error_listener)
        parser.file_input()

        if error_listener.errors:
            return {
                'supported': True,
                'valid': False,
                'errors': error_listener.errors[:5],
                'message': f'Found {len(error_listener.errors)} syntax error(s)'
            }

        return {
            'supported': True,
            'valid': True,
            'errors': [],
            'message': 'Valid Python syntax'
        }
    except Exception:
        return {
            'supported': True,
            'valid': None,
            'errors': [],
            'message': 'Syntax validation encountered an internal error'
        }


def _validate_javascript(code):
    try:
        from JavaScriptLexer import JavaScriptLexer
        from JavaScriptParser import JavaScriptParser

        error_listener = SyntaxErrorCollector()
        input_stream = InputStream(code)
        lexer = JavaScriptLexer(input_stream)
        lexer.removeErrorListeners()
        lexer.addErrorListener(error_listener)
        stream = CommonTokenStream(lexer)
        parser = JavaScriptParser(stream)
        parser.removeErrorListeners()
        parser.addErrorListener(error_listener)
        parser.program()

        if error_listener.errors:
            return {
                'supported': True,
                'valid': False,
                'errors': error_listener.errors[:5],
                'message': f'Found {len(error_listener.errors)} syntax error(s)'
            }

        return {
            'supported': True,
            'valid': True,
            'errors': [],
            'message': 'Valid JavaScript syntax'
        }
    except Exception:
        return {
            'supported': True,
            'valid': None,
            'errors': [],
            'message': 'Syntax validation encountered an internal error'
        }


def _validate_java(code):
    try:
        from JavaLexer import JavaLexer
        from JavaParser import JavaParser

        error_listener = SyntaxErrorCollector()
        input_stream = InputStream(code)
        lexer = JavaLexer(input_stream)
        lexer.removeErrorListeners()
        lexer.addErrorListener(error_listener)
        stream = CommonTokenStream(lexer)
        parser = JavaParser(stream)
        parser.removeErrorListeners()
        parser.addErrorListener(error_listener)
        parser.compilationUnit()

        if error_listener.errors:
            return {
                'supported': True,
                'valid': False,
                'errors': error_listener.errors[:5],
                'message': f'Found {len(error_listener.errors)} syntax error(s)'
            }

        return {
            'supported': True,
            'valid': True,
            'errors': [],
            'message': 'Valid Java syntax'
        }
    except Exception:
        return {
            'supported': True,
            'valid': None,
            'errors': [],
            'message': 'Syntax validation encountered an internal error'
        }
