from rest_framework import serializers

from apps.assistant.blocks import BLOCK_TYPES
from apps.assistant.models import AssistantAction, ChatMessage, ChatSession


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


class BlockSerializer(serializers.Serializer):
    """Schema publication and test-time validation of server-built blocks."""

    type = serializers.ChoiceField(choices=BLOCK_TYPES)
    id = serializers.CharField(max_length=8)
    data = serializers.DictField()
    meta = serializers.DictField(required=False)


class ChatMessageSerializer(serializers.ModelSerializer):
    blocks = BlockSerializer(many=True, read_only=True)

    class Meta:
        model = ChatMessage
        fields = ["id", "role", "text", "blocks", "citations", "model", "created_at"]
        read_only_fields = fields


class AssistantActionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssistantAction
        fields = [
            "id",
            "session",
            "message",
            "tool",
            "status",
            "risk",
            "args",
            "args_hash",
            "preview",
            "result",
            "error",
            "expires_at",
            "created_at",
            "confirmed_at",
            "finished_at",
        ]
        read_only_fields = fields


class AskSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=2000)


class ConfirmSerializer(serializers.Serializer):
    args_hash = serializers.CharField(max_length=64)
    ack = serializers.BooleanField(required=False, default=False)


class SessionPatchSerializer(serializers.Serializer):
    portfolio_id = serializers.UUIDField(required=False, allow_null=True)
    as_of = serializers.DateField(required=False, allow_null=True)
