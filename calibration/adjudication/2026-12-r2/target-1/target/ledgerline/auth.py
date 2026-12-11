from functools import wraps

from flask import abort, request

ROLES = {"viewer": 1, "admin": 2}


def require_role(role):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            claimed = request.headers.get("X-Role", "")
            if ROLES.get(claimed, 0) < ROLES[role]:
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator
