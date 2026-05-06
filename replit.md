# Code Generation Agent

## Overview

A single Flask web application: **Code Generation Agent** (port 5000). AI-powered code generation using Google Gemini. Users sign in with their GitHub account, describe what code they need, select a programming language, and get generated code with ANTLR v4 syntax validation.

Authentication uses GitHub OAuth via Flask-Dance + Flask-Login (no Replit-specific dependency, so the app can be self-hosted anywhere). User accounts and OAuth tokens are persisted in PostgreSQL.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Stack
- **Backend**: Python Flask web server
- **Frontend**: Vanilla HTML/CSS/JavaScript (no framework)
- **Templates**: Jinja2 (Flask templates)
- **AI**: Google Gemini (configurable model, default gemini-2.5-flash) for code generation
- **Auth**: GitHub OAuth via Flask-Dance + Flask-Login
- **Database**: PostgreSQL via Flask-SQLAlchemy (users + OAuth token storage)
- **Syntax Validation**: ANTLR v4 parsers for Python, Java, and JavaScript
- **Syntax Highlighting**: Highlight.js (CDN)

### Files

| File | Purpose |
|------|---------|
| `main.py` | Entry point — imports the Flask app and routes, runs on port 5000 |
| `app.py` | Flask app + SQLAlchemy initialization + ProxyFix |
| `models.py` | SQLAlchemy models: `User` and `OAuth` (mandatory for Replit Auth) |
| `github_auth.py` | GitHub OAuth blueprint (`/auth/github`, `/auth/github/logout`), `@require_login` decorator |
| `routes.py` | Application routes: landing/home page, `/api/generate`, `/api/clear-history` |
| `syntax_validator.py` | ANTLR v4-based syntax validation for Python, JavaScript, and Java |
| `templates/landing.html` | Landing page shown to logged-out users with the Sign-in button |
| `templates/codegen.html` | Code Generation Agent page (logged-in users) |
| `templates/403.html` | Auth error page |
| `static/codegen.css` | CSS styles for the agent UI |
| `parsers/python3/` | ANTLR-generated Python3 lexer and parser |
| `parsers/java/` | ANTLR-generated Java lexer and parser |
| `parsers/javascript/` | ANTLR-generated JavaScript lexer and parser |
| `grammars/` | ANTLR v4 grammar source files (.g4) and base classes |
| `antlr_tools/` | ANTLR v4 tool JAR for parser generation |

### How It Works

1. Logged-out users see a landing page at `/` with a "Sign in with GitHub" button.
2. Sign-in goes through `/auth/github` → GitHub's OAuth authorization screen (scopes `read:user user:email`).
3. On callback at `/auth/github/authorized`, the app calls GitHub's `/user` (and `/user/emails` if needed), upserts the user into the `users` table keyed by GitHub's numeric user id, and stores the OAuth token in `flask_dance_oauth`.
4. Logged-in users see the chat-style code generation UI with their name, avatar, and a Sign-out button.
5. The user types a requirement and selects a programming language; the backend sends it to Gemini with conversation context.
6. Generated code is parsed through ANTLR v4 grammars for syntax validation when applicable.
7. Chat history is maintained server-side per Flask session for multi-turn refinement.
8. Code is displayed with Highlight.js syntax highlighting, copy-to-clipboard, and a validation badge.

### API Endpoints

| Endpoint | Method | Auth | Purpose |
|----------|--------|------|---------|
| `/` | GET | public | Landing page (logged-out) or Code Generation page (logged-in) |
| `/auth/github` | GET | public | Start GitHub OAuth flow |
| `/auth/github/authorized` | GET | public | GitHub OAuth callback |
| `/auth/github/logout` | GET | required | End session and redirect home |
| `/api/generate` | POST | required | Generate code: `{"requirement": "...", "language": "..."}` |
| `/api/clear-history` | POST | required | Clear code generation chat history |

### Supported Languages for Code Generation
Python, Java, JavaScript, C++, C#, Go, Ruby, TypeScript, Rust, PHP, Swift, Kotlin

### Syntax Validation (ANTLR v4)
- **Python**: ANTLR v4 Python3 grammar parser (Python3Lexer.g4/Python3Parser.g4)
- **JavaScript**: ANTLR v4 JavaScript grammar parser (JavaScriptLexer.g4/JavaScriptParser.g4)
- **Java**: ANTLR v4 Java grammar parser (JavaLexer.g4/JavaParser.g4)
- Other languages: Code generation works but without syntax validation

### Error Handling
- Empty input validation (400 response)
- 4000 character limit on code generation requirements
- Network error handling with user-friendly messages
- Gemini API error handling (generic user-safe messages, detailed logging server-side); 429/rate-limit detection

## External Dependencies

| Library | Purpose |
|---------|---------|
| `flask` | Web framework |
| `flask-sqlalchemy` | ORM for PostgreSQL |
| `flask-login` | Session/user management |
| `flask-dance` | OAuth2 client (used as OpenID Connect consumer) |
| `oauthlib` / `pyjwt` | OAuth + JWT decoding |
| `psycopg2-binary` | PostgreSQL driver |
| `google-genai` | Google Gemini client |
| `antlr4-python3-runtime` | ANTLR v4 runtime for syntax validation parsers |
| Highlight.js (CDN) | Client-side syntax highlighting for code blocks |

## Environment Variables

| Variable | Purpose |
|----------|---------|
| `SESSION_SECRET` | Flask session secret (any long random string) |
| `DATABASE_URL` | PostgreSQL connection string |
| `GITHUB_OAUTH_CLIENT_ID` | GitHub OAuth App Client ID (from github.com/settings/developers) |
| `GITHUB_OAUTH_CLIENT_SECRET` | GitHub OAuth App Client Secret |
| `GOOGLE_API_KEY` | Google Gemini API key for code generation |
| `GEMINI_MODEL` | Gemini model name (default: `gemini-2.5-flash`) |
| `OAUTHLIB_INSECURE_TRANSPORT` | Set to `1` only for local HTTP development (never in prod) |

## System Dependencies

| Package | Purpose |
|---------|---------|
| `jdk` | Java JDK for ANTLR v4 grammar compilation |

## Workflows

- **Code Generator Agent**: `python main.py` on port 5000 (webview)
