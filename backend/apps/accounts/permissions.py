from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsInstitutionAdmin(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and (request.user.is_admin or request.user.is_superuser)


class IsInstitutionAdminOrReadOnly(BasePermission):
    """
    Any authenticated user in the institution can read (GET, HEAD, OPTIONS).
    Only institution admins can write (POST, PUT, PATCH, DELETE).
    """
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.user.is_admin or request.user.is_superuser


class IsProctor(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and (request.user.is_proctor or request.user.is_admin)


class IsSameInstitution(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.user.is_superuser:
            return True
        if hasattr(obj, 'institution'):
            return obj.institution_id == request.user.institution_id
        if hasattr(obj, 'institution_id'):
            return obj.institution_id == request.user.institution_id
        return False
