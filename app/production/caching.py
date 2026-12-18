"""Flask-caching instance and a small keyed get/set helper.

The helper keeps cache keys deterministic per endpoint + query so it can be
called from MethodView handlers (where the ``@cache.cached`` decorator is
awkward). Caching is always functional (in-memory when ``CACHE_TYPE=simple``);
set ``CACHE_TYPE=redis`` for a shared cache across WSGI workers.
"""
import hashlib
import json

from flask_caching import Cache

# Reads CACHE_TYPE / CACHE_REDIS_URL / CACHE_DEFAULT_TIMEOUT / CACHE_KEY_PREFIX
# from the Flask app config at ``init_app`` time.
cache = Cache()


def _serialize(value):
    # The service layer returns JSON-serializable dicts (they are sent as API
    # responses). JSON keeps the value portable across the memory and Redis
    # backends and avoids pickling trust issues.
    return json.dumps(value, sort_keys=True, default=str)


def _deserialize(raw):
    return json.loads(raw)


def cache_get(key):
    try:
        raw = cache.get(key)
    except Exception:
        return None
    if raw is None:
        return None
    try:
        return _deserialize(raw)
    except (TypeError, ValueError):
        return None


def cache_set(key, value, timeout=None):
    if timeout is None:
        from flask import current_app
        timeout = current_app.config.get("CACHE_DEFAULT_TIMEOUT", 300)
    cache.set(key, _serialize(value), timeout=timeout)


def make_key(namespace, *parts):
    """Build a stable cache key from a namespace and the given argument
    parts (typically the request query dict)."""
    payload = json.dumps(
        {"namespace": namespace, "args": list(map(str, parts))},
        sort_keys=True,
    )
    digest = hashlib.sha1(payload.encode("utf-8")).hexdigest()  # nosec
    return f"stubase:{namespace}:{digest}"
