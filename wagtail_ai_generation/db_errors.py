from __future__ import annotations

from django.db.utils import DatabaseError, ProgrammingError
from django.utils.translation import gettext as _


def format_database_error(exc: BaseException) -> str:
    """Prefer the root DB error over PostgreSQL 'transaction is aborted' noise."""
    root = _walk_database_causes(exc)
    if root is not None:
        message = str(root)
        if "wagtailsearch_indexentry" in message and "does not exist" in message.lower():
            return _(
                "Wagtail search tables are out of date. Run: python manage.py migrate wagtailsearch"
            )
        return message
    return str(exc)


def _walk_database_causes(exc: BaseException) -> BaseException | None:
    seen: set[int] = set()
    current: BaseException | None = exc
    programming: BaseException | None = None

    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if isinstance(current, ProgrammingError):
            programming = current
        elif isinstance(current, DatabaseError) and "aborted" not in str(current).lower():
            return current
        current = current.__cause__ or current.__context__

    return programming or (None if "aborted" in str(exc).lower() else exc)