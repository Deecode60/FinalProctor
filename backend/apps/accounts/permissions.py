from rest_framework.permissions import BasePermission


class IsInstitutionAdmin(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and (request.user.is_admin or request.user.is_superuser)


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
        return True
