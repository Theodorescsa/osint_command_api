from django.contrib import admin
from django.urls import path, include
from django.http import JsonResponse # Thêm thư viện này

from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView

# Tạo một hàm view đơn giản cho trang chủ
def api_root_view(request):
    return JsonResponse({
        "message": "Hệ thống Automation Phonefarm API đang hoạt động!",
        "docs": "/api/docs/"
    })

urlpatterns = [
    # Gắn view vừa tạo vào đường dẫn gốc ''
    path('', api_root_view, name='api-root'), 
    
    path('admin/', admin.site.urls),

    # Endpoints cho JWT Authentication
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),

    # Endpoints cho Schema và Swagger UI
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
    
    path('api/device/', include('app_device.api.urls')),
]