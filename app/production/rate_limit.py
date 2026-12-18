"""HTTP rate limiting via flask-limiter.

``init(app)`` builds a ``Limiter`` with the global default limit and stores it.
The ``login_limit`` / ``export_limit`` decorators, applied to the specific
view functions in the route modules, bind the per-endpoint limit strings
from ``Config``. When ``RATELIMIT_ENABLED`` is false the decorators are
no-ops, so the app runs unrestricted in local development.

``init`` must be called before the route modules are imported (the
decorators run at import time); the application factory does this.
"""
import logging

logger = logging.getLogger("stubase.ratelimit")

_limiter = None
_config = None


def init(app):
    """Create the shared limiter (idempotent) and remember the config."""
    global _limiter, _config
    _config = app.config
    if _limiter is not None:
        return _limiter

    if not app.config.get("RATELIMIT_ENABLED", True):
        logger.info("Rate limiting disabled (RATELIMIT_ENABLED=false)")
        return None

    from flask_limiter import Limiter
    from flask_limiter.util import get_remote_address

    _limiter = Limiter(
        get_remote_address,
        app=app,
        # ``default_limits`` is iterated by flask-limiter, so it must be a
        # list of limit strings — a bare string would be consumed
        # character-by-character ("1000 per hour" -> "1").
        default_limits=[
            app.config.get("RATELIMIT_DEFAULT", "1000 per hour")
        ],
        enabled=True,
        headers_enabled=True,
    )
    logger.info("Rate limiting enabled: default=%s",
                app.config.get("RATELIMIT_DEFAULT"))
    return _limiter


def login_limit(fn):
    """Apply the per-minute authentication limit to a view function."""
    if _limiter is None:
        return fn
    limit = _config.get("RATELIMIT_LOGIN", "20 per minute")
    return _limiter.limit(limit, scope="auth-login")(fn)


def export_limit(fn):
    """Apply the per-hour report/export limit to a view function."""
    if _limiter is None:
        return fn
    limit = _config.get("RATELIMIT_EXPORT", "30 per hour")
    return _limiter.limit(limit, scope="auth-export")(fn)
