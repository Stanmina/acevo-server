"""Who may run administrative bot commands."""

from __future__ import annotations


def is_admin(*, manage_guild: bool = False, role_ids=(), admin_role_id: int | None = None) -> bool:
    """Guild managers are admins, and so is anyone with the configured role."""
    if manage_guild:
        return True
    if admin_role_id is None:
        return False
    return admin_role_id in {int(role_id) for role_id in role_ids}
