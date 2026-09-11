from django.contrib import admin

from apps.assistant.models import ChatMessage, ChatSession


class MessageInline(admin.TabularInline):
    model = ChatMessage
    extra = 0
    readonly_fields = [
        "role",
        "text",
        "citations",
        "model",
        "input_tokens",
        "output_tokens",
        "created_at",
    ]


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "portfolio", "as_of", "updated_at"]
    inlines = [MessageInline]
