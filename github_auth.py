import os
from functools import wraps
from urllib.parse import urlparse

# GitHub returns scopes in a different order/format than requested; relax strict checking.
os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")

from flask import session, redirect, request, render_template, url_for
from flask_dance.contrib.github import make_github_blueprint, github
from flask_dance.consumer import oauth_authorized, oauth_error
from flask_dance.consumer.storage.sqla import SQLAlchemyStorage
from flask_login import LoginManager, login_user, logout_user, current_user
from sqlalchemy.exc import NoResultFound

from app import app, db
from models import OAuth, User

if os.environ.get("FLASK_ENV") == "development" or os.environ.get("OAUTHLIB_INSECURE_TRANSPORT"):
    os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")

login_manager = LoginManager(app)
login_manager.login_view = "github.login"


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(user_id)


def make_github_auth_blueprint():
    client_id = os.environ.get("GITHUB_OAUTH_CLIENT_ID")
    client_secret = os.environ.get("GITHUB_OAUTH_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise SystemExit(
            "GITHUB_OAUTH_CLIENT_ID and GITHUB_OAUTH_CLIENT_SECRET must be set"
        )

    blueprint = make_github_blueprint(
        client_id=client_id,
        client_secret=client_secret,
        scope="read:user user:email",
        storage=SQLAlchemyStorage(
            OAuth, db.session, user=current_user, user_required=False
        ),
    )

    @blueprint.route("/logout")
    def logout():
        try:
            del blueprint.token
        except Exception:
            pass
        logout_user()
        # Also send the user through GitHub's logout so the next sign-in
        # requires fresh credentials (allowing account switching).
        return redirect("https://github.com/logout")

    @blueprint.route("/error")
    def error():
        return render_template("403.html"), 403

    return blueprint


@oauth_authorized.connect
def on_github_logged_in(blueprint, token):
    if not token:
        return False

    resp = blueprint.session.get("/user")
    if not resp.ok:
        return False

    info = resp.json()
    github_id = str(info.get("id") or "")
    if not github_id:
        return False

    email = info.get("email")
    if not email:
        emails_resp = blueprint.session.get("/user/emails")
        if emails_resp.ok:
            emails = emails_resp.json() or []
            primary = next(
                (e for e in emails if e.get("primary") and e.get("verified")),
                None,
            )
            if primary:
                email = primary.get("email")
            elif emails:
                email = emails[0].get("email")

    name = info.get("name") or info.get("login") or ""
    name_parts = name.split(" ", 1) if name else [""]
    first_name = name_parts[0] if name_parts else ""
    last_name = name_parts[1] if len(name_parts) > 1 else ""

    user = User.query.get(github_id)
    if user is None:
        user = User(id=github_id)
    user.email = email
    user.first_name = first_name or info.get("login")
    user.last_name = last_name
    user.profile_image_url = info.get("avatar_url")
    db.session.merge(user)
    db.session.commit()

    login_user(user)

    try:
        oauth_row = OAuth.query.filter_by(
            provider=blueprint.name, user_id=user.id
        ).one()
        oauth_row.token = token
    except NoResultFound:
        oauth_row = OAuth(provider=blueprint.name, user_id=user.id, token=token)
        db.session.add(oauth_row)
    db.session.commit()

    next_url = session.pop("next_url", None)
    if _is_safe_redirect_url(next_url):
        return redirect(next_url)

    return redirect(url_for("index"))


@oauth_error.connect
def on_github_error(blueprint, error, error_description=None, error_uri=None):
    return redirect(url_for("github.error"))


def _is_safe_redirect_url(target):
    if not target:
        return False
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc:
        return False
    return target.startswith("/") and not target.startswith("//")


def _get_next_navigation_url(req):
    is_navigation = (
        req.headers.get("Sec-Fetch-Mode") == "navigate"
        and req.headers.get("Sec-Fetch-Dest") == "document"
    )
    candidate = req.full_path if (is_navigation and req.query_string) else req.path
    return candidate if _is_safe_redirect_url(candidate) else "/"


def require_login(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated:
            session["next_url"] = _get_next_navigation_url(request)
            return redirect(url_for("github.login"))
        return f(*args, **kwargs)

    return decorated
