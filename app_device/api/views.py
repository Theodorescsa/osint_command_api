# app_device/api/views.py
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from drf_spectacular.utils import extend_schema

from app_device.api.serializers import AutoCommentSerializer, ReportSerializer
from app_device.tasks import task_auto_comment, task_auto_report
from app_device.services.adb_core import _adb

class DeviceListView(APIView):
    @extend_schema(summary="Lấy danh sách thiết bị ADB", responses={200: dict})
    def get(self, request):
        out, err, code = _adb("devices", device_id=None)
        raw = (out or "") + (err or "")
        devices = []
        for line in raw.splitlines():
            line = line.strip()
            if not line or line.startswith("List of devices"):
                continue
            parts = line.split()
            if len(parts) >= 2:
                devices.append({"device_id": parts[0], "status": parts[1]})
        return Response({"devices": devices, "count": len(devices)}, status=status.HTTP_200_OK)


class AutoCommentView(APIView):
    @extend_schema(
        summary="Thực hiện Auto Comment (Bất đồng bộ)", 
        request=AutoCommentSerializer,
        responses={202: dict}
    )
    def post(self, request):
        serializer = AutoCommentSerializer(data=request.data)
        if serializer.is_valid():
            # Đẩy việc cho Worker Celery xử lý ngầm, API trả về HTTP 202 Accepted ngay lập tức
            task = task_auto_comment.delay(serializer.validated_data)
            
            return Response({
                "message": "Đã đưa lệnh Auto Comment vào hàng đợi thành công.",
                "task_id": task.id
            }, status=status.HTTP_202_ACCEPTED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class AutoReportView(APIView):
    @extend_schema(
        summary="Thực hiện Auto Report (Bất đồng bộ)", 
        request=ReportSerializer,
        responses={202: dict}
    )
    def post(self, request):
        serializer = ReportSerializer(data=request.data)
        if serializer.is_valid():
            task = task_auto_report.delay(serializer.validated_data)
            return Response({
                "message": "Đã đưa lệnh Auto Report vào hàng đợi thành công.",
                "task_id": task.id
            }, status=status.HTTP_202_ACCEPTED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)