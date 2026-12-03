from rest_framework.permissions import SAFE_METHODS, BasePermission


class PropietarioConGuardian(BasePermission):
    """Permiso por objeto: el usuario debe tener view/change/delete sobre ESE objeto (django-guardian)."""

    def has_object_permission(self, request, view, obj):
        modelo = obj._meta.model_name
        if request.method in SAFE_METHODS:
            accion = "view"
        elif request.method == "DELETE":
            accion = "delete"
        else:
            accion = "change"
        return request.user.has_perm(f"core.{accion}_{modelo}", obj)
