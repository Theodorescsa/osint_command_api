# app_device/api/serializers.py
from rest_framework import serializers

class AutoCommentSerializer(serializers.Serializer):
    device_id = serializers.CharField(max_length=100, help_text="ADB device serial")
    target = serializers.CharField(help_text="Link bài viết / Livestream")
    content = serializers.CharField(help_text="Nội dung comment (hỗ trợ spin dạng {a|b})")
    package_facebook = serializers.CharField(default="com.facebook.katana")

class ReportSerializer(serializers.Serializer):
    device_id = serializers.CharField(max_length=100, help_text="ADB device serial")
    package_facebook = serializers.CharField(default="com.facebook.katana")
    mode = serializers.ChoiceField(choices=[('POST', 'POST'), ('PROFILE_PAGE', 'PROFILE_PAGE')], default='POST')
    target = serializers.CharField(help_text="Link bài viết hoặc ID/Username")
    reason_parent = serializers.CharField(default="Random")
    reason_child = serializers.CharField(default="Random")
    timeout_seconds = serializers.IntegerField(default=30)