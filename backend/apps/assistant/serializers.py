from rest_framework import serializers

from apps.assistant.models import ChatMessage, ChatSession


class ChatSessionSerializer(serializers.ModelSerializer):
    portfolio_name = serializers.CharField(source="portfolio.name", read_only=True, default="")
    message_count = serializers.IntegerField(read_only=True, default=0)
    last_message_at = serializers.DateTimeField(read_only=True, default=None)

    class Meta:
        model = ChatSession
        fields = [
            "id",
            "portfolio",
            "portfolio_name",
            "as_of",
            "title",
            "message_count",
            "last_message_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class ChatMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatMessage
        fields = ["id", "role", "text", "citations", "model", "created_at"]
        read_only_fields = fields


class AskSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=2000)
