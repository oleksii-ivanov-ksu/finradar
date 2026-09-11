from rest_framework import serializers


class EventInSerializer(serializers.Serializer):
    action = serializers.CharField(max_length=64)
    payload = serializers.DictField(required=False, default=dict)
    client_time = serializers.DateTimeField(required=False, allow_null=True, default=None)
    experiment = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")
    condition_id = serializers.CharField(
        max_length=32, required=False, allow_blank=True, default=""
    )
    scenario_id = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")
    ui_version = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")


class EventBatchSerializer(serializers.Serializer):
    events = EventInSerializer(many=True, max_length=100)
