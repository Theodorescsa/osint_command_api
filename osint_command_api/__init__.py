# Import celery app để nó luôn được khởi tạo khi Django bắt đầu
from .celery import app as celery_app

__all__ = ('celery_app',)