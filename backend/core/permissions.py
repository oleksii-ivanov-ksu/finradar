from rest_framework.permissions import BasePermission


class IsOwner(BasePermission):
    """Object-level check: ``obj.owner_id`` (or ``obj.user_id``) must match the request user."""

    def has_object_permission(self, request, view, obj) -> bool:
        owner_id = getattr(obj, "owner_id", None) or getattr(obj, "user_id", None)
        return owner_id == request.user.id
