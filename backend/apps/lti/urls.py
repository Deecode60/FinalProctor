from django.urls import path

from .views import LtiLaunchView, LtiOIDCLoginView

urlpatterns = [
    path('login/', LtiOIDCLoginView.as_view(), name='lti_oidc_login'),
    path('launch/', LtiLaunchView.as_view(), name='lti_launch'),
]
