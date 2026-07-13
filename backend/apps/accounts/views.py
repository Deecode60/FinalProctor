from django.utils import timezone
from rest_framework import generics, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import Institution, User
from .serializers import (
    ChangePasswordSerializer,
    InstitutionDetailSerializer,
    InstitutionSerializer,
    RegisterUserSerializer,
    UserSerializer,
)
from .permissions import IsInstitutionAdmin, IsSameInstitution


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterUserSerializer
    permission_classes = (permissions.AllowAny,)


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def get_object(self):
        return self.request.user


class ChangePasswordView(generics.UpdateAPIView):
    serializer_class = ChangePasswordSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def get_object(self):
        return self.request.user

    def update(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data['new_password'])
        request.user.save(update_fields=['password'])
        return Response({'detail': 'Password updated.'})


class InstitutionViewSet(viewsets.ModelViewSet):
    """
    Admins see and manage their own institution only.
    Superusers see all.
    """
    permission_classes = (permissions.IsAuthenticated, IsInstitutionAdmin)

    def get_queryset(self):
        if self.request.user.is_superuser:
            return Institution.objects.all().order_by('name')
        return Institution.objects.filter(id=self.request.user.institution_id).order_by('name')

    def get_serializer_class(self):
        if self.action in ('retrieve', 'update', 'partial_update'):
            return InstitutionDetailSerializer
        return InstitutionSerializer


class UserViewSet(viewsets.ModelViewSet):
    """Institution admins manage users within their institution."""
    serializer_class = UserSerializer
    permission_classes = (permissions.IsAuthenticated, IsInstitutionAdmin, IsSameInstitution)

    def get_queryset(self):
        return User.objects.filter(institution=self.request.user.institution).select_related(
            'institution', 'department'
        ).order_by('name')

    @action(detail=True, methods=['post'], url_path='deactivate')
    def deactivate(self, request, pk=None):
        user = self.get_object()
        user.is_active = False
        user.save(update_fields=['is_active'])
        return Response({'detail': 'User deactivated.'})

    @action(detail=True, methods=['post'], url_path='activate')
    def activate(self, request, pk=None):
        user = self.get_object()
        user.is_active = True
        user.save(update_fields=['is_active'])
        return Response({'detail': 'User activated.'})
