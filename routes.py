import logging
import os
import time
import uuid
from flask import render_template, request, jsonify, session
from flask_login import current_user
from google import genai
from google.genai import types
from google.genai import errors as genai_errors

from app import app
from github_auth import require_login, make_github_auth_blueprint
from syntax_validator import validate_syntax

app.register_blueprint(make_github_auth_blueprint(), url_prefix="/auth")

logger = logging.getLogger(__name__)

GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
gemini_client = genai.Client(api_key=GOOGLE_API_KEY) if GOOGLE_API_KEY else None

chat_sessions = {}
MAX_HISTORY = 40
SESSION_TTL = 3600
MAX_SESSIONS = 1000

SUPPORTED_LANGUAGES = [
    'ABAP', 'Python', 'Java', 'JavaScript', 'C++', 'C#', 'Go', 'Ruby',
    'TypeScript', 'Rust', 'PHP', 'Swift', 'Kotlin'
]


@app.before_request
def make_session_permanent():
    session.permanent = True


def _get_session_id():
    if 'codegen_session_id' not in session:
        session['codegen_session_id'] = str(uuid.uuid4())
    return session['codegen_session_id']


def _evict_stale_sessions():
    if len(chat_sessions) <= MAX_SESSIONS:
        return
    now = time.time()
    stale = [k for k, v in chat_sessions.items()
             if now - v.get('_ts', 0) > SESSION_TTL]
    for k in stale:
        del chat_sessions[k]
    if len(chat_sessions) > MAX_SESSIONS:
        oldest = sorted(chat_sessions, key=lambda k: chat_sessions[k].get('_ts', 0))
        for k in oldest[:len(chat_sessions) - MAX_SESSIONS]:
            del chat_sessions[k]


def _get_chat_history():
    sid = _get_session_id()
    _evict_stale_sessions()
    if sid not in chat_sessions:
        chat_sessions[sid] = {'_ts': time.time(), 'messages': []}
    chat_sessions[sid]['_ts'] = time.time()
    return chat_sessions[sid]['messages']


def _strip_code_fences(text):
    text = text.strip()
    lines = text.split('\n')
    if lines and lines[0].startswith('```'):
        lines = lines[1:]
    if lines and lines[-1].strip() == '```':
        lines = lines[:-1]
    return '\n'.join(lines)


@app.route('/')
def index():
    if not current_user.is_authenticated:
        return render_template('landing.html')
    return render_template(
        'codegen.html',
        languages=SUPPORTED_LANGUAGES,
        user=current_user,
    )


@app.route('/api/generate', methods=['POST'])
@require_login
def generate_code():
    if not gemini_client:
        return jsonify({'success': False, 'error': 'AI service is not configured.'}), 500

    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'error': 'Invalid request.'}), 400

    requirement = data.get('requirement', '').strip()
    language = data.get('language', '').strip()

    if not requirement:
        return jsonify({'success': False, 'error': 'Please describe what you need.'}), 400

    if len(requirement) > 4000:
        return jsonify({'success': False, 'error': 'Requirement is too long. Please limit to 4000 characters.'}), 400

    if language not in SUPPORTED_LANGUAGES:
        return jsonify({'success': False, 'error': 'Unsupported language selected.'}), 400

    history = _get_chat_history()

    system_instruction = (
        f'You are an expert {language} programmer. Generate clean, well-structured, '
        f'working {language} code based on user requirements. '
        f'Return ONLY the code without any explanations, markdown formatting, or code fences. '
        f'Do not wrap the code in ```{language.lower()}``` or any other markers. '
        f'Just output the raw code directly.'
    )

    contents = []
    for msg in history[-20:]:
        role = 'user' if msg['role'] == 'user' else 'model'
        contents.append(types.Content(role=role, parts=[types.Part(text=msg['content'])]))
    contents.append(types.Content(role='user', parts=[types.Part(text=requirement)]))

    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        max_output_tokens=4096,
    )

    last_error = None
    for attempt in range(3):
        try:
            response = gemini_client.models.generate_content(
                model=GEMINI_MODEL,
                contents=contents,
                config=config,
            )

            generated_code = response.text or ''
            generated_code = _strip_code_fences(generated_code)
            validation = validate_syntax(generated_code, language)

            history.append({'role': 'user', 'content': requirement})
            history.append({'role': 'assistant', 'content': generated_code})

            if len(history) > MAX_HISTORY:
                del history[:len(history) - MAX_HISTORY]

            return jsonify({
                'success': True,
                'code': generated_code,
                'language': language,
                'validation': validation,
            })

        except genai_errors.ServerError as e:
            last_error = e
            logger.warning("Gemini server error (attempt %d/3): %s", attempt + 1, e)
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            return jsonify({
                'success': False,
                'error': 'The AI service is temporarily overloaded. Please try again in a moment.',
            }), 503

        except genai_errors.ClientError as e:
            logger.warning("Gemini client error: %s", e)
            status = getattr(e, 'code', None) or getattr(e, 'status_code', None)
            if status == 429:
                return jsonify({
                    'success': False,
                    'error': 'Rate limit reached. Please wait about a minute and try again.',
                }), 429
            if status == 401 or status == 403:
                return jsonify({
                    'success': False,
                    'error': 'AI service authentication failed. Please check the API key.',
                }), 500
            return jsonify({
                'success': False,
                'error': 'The AI service rejected the request. Please try rewording your prompt.',
            }), 400

        except Exception as e:
            logger.exception("Code generation failed")
            error_msg = str(e).lower()
            if '429' in error_msg or 'resource_exhausted' in error_msg or 'rate' in error_msg:
                return jsonify({
                    'success': False,
                    'error': 'Rate limit reached. Please wait about a minute and try again.',
                }), 429
            return jsonify({
                'success': False,
                'error': 'Failed to generate code. Please try again.',
            }), 500

    logger.error("Gemini repeatedly unavailable: %s", last_error)
    return jsonify({
        'success': False,
        'error': 'The AI service is temporarily overloaded. Please try again in a moment.',
    }), 503


@app.route('/api/clear-history', methods=['POST'])
@require_login
def clear_history():
    sid = _get_session_id()
    chat_sessions.pop(sid, None)
    return jsonify({'success': True})
