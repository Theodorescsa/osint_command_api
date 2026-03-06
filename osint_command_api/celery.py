import os
from celery import Celery

# Đặt module settings mặc định cho chương trình celery.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'osint_command_api.settings')

app = Celery('osint_command_api')

# Sử dụng chuỗi cấu hình từ settings.py của Django.
# namespace='CELERY' có nghĩa là tất cả các cấu hình liên quan đến celery 
# trong settings.py phải bắt đầu bằng 'CELERY_'
app.config_from_object('django.conf:settings', namespace='CELERY')

# Tự động tìm kiếm các file tasks.py trong tất cả các app đã đăng ký
app.autodiscover_tasks()

@app.task(bind=True, ignore_result=True)
def debug_task(self):
    print(f'Request: {self.request!r}')