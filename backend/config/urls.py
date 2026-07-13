from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

from config.health import HealthCheckView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/accounts/',     include('apps.accounts.urls')),
    path('api/institutions/', include('apps.institutions.urls')),
    path('api/exams/',        include('apps.exams.urls')),
    path('api/sessions/',     include('apps.sessions.urls')),
    path('lti/',              include('apps.lti.urls')),
    path('api/health/',       HealthCheckView.as_view(), name='health'),
]

if settings.DEBUG:
    import debug_toolbar
    urlpatterns += [path('__debug__/', include(debug_toolbar.urls))]
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
