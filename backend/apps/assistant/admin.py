from django.contrib import admin

from apps.assistant.models import AssistantAction, ChatMessage, ChatSession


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


@admin.register(AssistantAction)
class AssistantActionAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "tool", "status", "risk", "created_at", "confirmed_at"]
    list_filter = ["tool", "status", "risk"]
    readonly_fields = [
        "session",
        "message",
        "user",
        "portfolio",
        "tool",
        "args",
        "args_hash",
        "preview",
        "result",
        "error",
        "expires_at",
        "confirmed_at",
        "finished_at",
    ]
