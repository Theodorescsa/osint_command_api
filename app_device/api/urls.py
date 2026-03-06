from django.urls import path
from .views import DeviceListView, AutoCommentView, AutoReportView

urlpatterns = [
    path('devices/', DeviceListView.as_view(), name='device-list'),
    path('comment/', AutoCommentView.as_view(), name='auto-comment'),
    path('report/', AutoReportView.as_view(), name='auto-report'),
]