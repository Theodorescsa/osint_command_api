# app_device/tasks.py
from celery import shared_task
import logging

# Import logic thuần từ lớp services
from app_device.services.autocomment import run_auto_comment
from app_device.services.autoreport import run_report

logger = logging.getLogger(__name__)

@shared_task(bind=True)
def task_auto_comment(self, request_data: dict):
    """Task chạy ngầm Auto Comment trên thiết bị thật"""
    logger.info(f"Bắt đầu task comment cho device: {request_data.get('device_id')}")
    
    # Ở đây chúng ta pass dict data vào service (bạn có thể cần sửa hàm run_auto_comment 
    # trong services/autocomment.py một xíu để nó nhận tham số là dict thay vì Pydantic object)
    try:
        result = run_auto_comment(request_data) 
        # Tương lai: Có thể lưu result vào Database ở đây
        return {"status": "success", "result": result}
    except Exception as e:
        logger.error(f"Lỗi khi auto comment: {str(e)}")
        return {"status": "error", "message": str(e)}

@shared_task(bind=True)
def task_auto_report(self, request_data: dict):
    """Task chạy ngầm Auto Report"""
    try:
        result = run_report(request_data)
        return {"status": "success", "result": result}
    except Exception as e:
        return {"status": "error", "message": str(e)}