from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsOwner(BasePermission):
    """Object-level check: ``obj.owner_id`` (or ``obj.user_id``) must match the request user."""

    def has_object_permission(self, request, view, obj) -> bool:
        owner_id = getattr(obj, "owner_id", None) or getattr(obj, "user_id", None)
        return owner_id == request.user.id


class DemoReadOnly(BasePermission):
    """Demo accounts browse everything but write nothing.

    Exceptions are the demo's whole point: running the recommendation method (creating a
    proposal), talking to Sofia (sessions and messages), interface preferences on ``me``,
    token refresh and research event logging. Every other unsafe request is refused with
    ``403 demo_read_only`` — the ledger, plan application, decisions, portfolios, the risk
    profile and Sofia's action confirmations stay read-only.
    """

    message = "Demo account is read-only: browse freely, run the method — but nothing is saved."
    code = "demo_read_only"
    ALLOWED_URL_NAMES = frozenset(
        {
            "proposal-list",  # POST = compute a proposal (the method itself)
            "session",  # Sofia: new chat
            "session-detail",  # Sofia: rename / delete own chat
            "messages",  # Sofia: ask
            "me",  # language / consent toggles
            "token-refresh",
            "token-obtain",
            "demo-login",
            "events",  # research log
        }
    )

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        if request.method in SAFE_METHODS or user is None or not getattr(user, "is_demo", False):
            return True
        match = getattr(request, "resolver_match", None)
        return bool(match and match.url_name in self.ALLOWED_URL_NAMES)
