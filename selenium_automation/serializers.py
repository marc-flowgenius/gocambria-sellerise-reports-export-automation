# Simplified serializers - keeping minimal for future use
from rest_framework import serializers


class BrowserRequestSerializer(serializers.Serializer):
    """
    Serializer for browser requests.
    """
    url = serializers.URLField(required=False, default='https://www.google.com')