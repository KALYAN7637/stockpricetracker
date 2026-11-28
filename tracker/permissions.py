"""Role-based access control.

Rules
* Everyone who is logged in can VIEW every page.
* The admin (Kalyan) can UPDATE every portfolio page.
* A regular user (Mahesh, Kasi) can UPDATE only their own page.
* The Consolidated page is a read-only overview for everyone.

UI code uses can_edit() to decide what to show, and storage calls require_edit() before every write,
so the rule is enforced even if a UI check were missed.
"""
from tracker.config import ADMIN, OWNER_PAGES


class PermissionDenied(Exception):
    pass


def is_admin(user):
    return bool(user) and user.get("role") == ADMIN


def can_view(user, page):
    return bool(user)


def can_edit(user, owner):
    if not user or owner not in OWNER_PAGES:
        return False
    return is_admin(user) or user.get("username") == owner


def require_edit(user, owner):
    if not can_edit(user, owner):
        who = user.get("name") if user else "Anonymous"
        raise PermissionDenied(f"{who} is not allowed to update the {owner.title()} page.")
