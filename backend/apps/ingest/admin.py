"""Django admin for operator backfills: create a run, start it, watch progress and logs."""

from django import forms
from django.contrib import admin, messages
from django.db import transaction
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import path, reverse
from django.utils.html import format_html

from apps.ingest.models import BackfillPart, BackfillRun, BackfillStep
from apps.ingest.services import BackfillService
from apps.ingest.tasks import run_backfill, run_backfill_step

RUN_FIELDS = ("period_start", "period_end", "parts", "tickers", "note")
RUN_STATE_FIELDS = (
    "status",
    "progress",
    "steps_total",
    "steps_done",
    "steps_failed",
    "steps_skipped",
    "started_at",
    "finished_at",
    "created_by",
    "steps_link",
)


class BackfillRunForm(forms.ModelForm):
    parts = forms.MultipleChoiceField(
        choices=BackfillPart.choices,
        widget=forms.CheckboxSelectMultiple,
        initial=[p.value for p in BackfillPart],
        help_text="Data families to reload for the period.",
    )
    tickers = forms.CharField(
        required=False,
        widget=forms.TextInput(
            attrs={"size": 80, "placeholder": "AAPL, MSFT — empty = whole universe"}
        ),
        help_text="Comma-separated tickers; leave empty for every tracked instrument.",
    )

    class Meta:
        model = BackfillRun
        fields = RUN_FIELDS

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        if self.instance.pk and self.instance.tickers:
            self.initial["tickers"] = ", ".join(self.instance.tickers)

    def clean_tickers(self) -> list[str]:
        raw = self.cleaned_data.get("tickers") or ""
        return sorted({t.strip().upper() for t in raw.split(",") if t.strip()})

    def clean(self) -> dict:
        data = super().clean()
        start, end = data.get("period_start"), data.get("period_end")
        if start and end and start > end:
            self.add_error("period_end", "The period must end after it starts.")
        return data


class BackfillStepInline(admin.TabularInline):
    """Failed and active steps only; the full list has its own change list."""

    model = BackfillStep
    fields = ("kind", "instrument", "filing", "status", "attempts", "error")
    readonly_fields = fields
    can_delete = False
    extra = 0
    max_num = 0
    verbose_name_plural = "Failed / active steps"

    def get_queryset(self, request: HttpRequest):
        return (
            super()
            .get_queryset(request)
            .exclude(
                status__in=[
                    BackfillStep.Status.DONE,
                    BackfillStep.Status.PENDING,
                    BackfillStep.Status.SKIPPED,
                ]
            )
            .select_related("instrument", "filing__instrument")
        )

    def has_add_permission(self, request: HttpRequest, obj=None) -> bool:
        return False


@admin.register(BackfillRun)
class BackfillRunAdmin(admin.ModelAdmin):
    form = BackfillRunForm
    change_form_template = "admin/ingest/backfillrun/change_form.html"
    list_display = (
        "__str__",
        "status",
        "progress",
        "steps_total",
        "steps_done",
        "steps_failed",
        "created_by",
        "started_at",
        "finished_at",
    )
    list_filter = ("status",)
    readonly_fields = RUN_STATE_FIELDS
    fieldsets = (
        ("What to reload", {"fields": RUN_FIELDS}),
        ("State", {"fields": RUN_STATE_FIELDS}),
    )
    inlines = [BackfillStepInline]
    actions = ["start_runs", "cancel_runs"]

    # --- presentation ------------------------------------------------------------

    @admin.display(description="Progress")
    def progress(self, run: BackfillRun) -> str:
        return format_html(
            '<progress value="{}" max="100" style="width:120px"></progress> {}%',
            run.progress_percent,
            run.progress_percent,
        )

    @admin.display(description="Steps")
    def steps_link(self, run: BackfillRun) -> str:
        if not run.pk:
            return "—"
        url = reverse("admin:ingest_backfillstep_changelist") + f"?run__id__exact={run.pk}"
        return format_html('<a href="{}">All {} steps</a>', url, run.steps_total)

    def get_readonly_fields(self, request: HttpRequest, obj: BackfillRun | None = None):
        if obj is not None and obj.status != BackfillRun.Status.PENDING:
            return RUN_FIELDS + RUN_STATE_FIELDS
        return RUN_STATE_FIELDS

    def get_form(self, request: HttpRequest, obj=None, change=False, **kwargs):
        # Editable JSON fields are rendered by the custom form only while pending.
        if obj is not None and obj.status != BackfillRun.Status.PENDING:
            kwargs["fields"] = ("note",)
            kwargs["form"] = forms.ModelForm
        return super().get_form(request, obj, change=change, **kwargs)

    def has_delete_permission(self, request: HttpRequest, obj: BackfillRun | None = None) -> bool:
        if obj is not None and obj.status == BackfillRun.Status.RUNNING:
            return False
        return super().has_delete_permission(request, obj)

    def save_model(self, request: HttpRequest, obj: BackfillRun, form, change: bool) -> None:
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        extra_context = extra_context or {}
        if object_id:
            run = self.get_object(request, object_id)
            if run is not None:
                extra_context["backfill_run"] = run
                extra_context["backfill_summary"] = BackfillService.summary(run)
        return super().changeform_view(request, object_id, form_url, extra_context)

    # --- actions -----------------------------------------------------------------

    def get_urls(self):
        prefix = f"{self.model._meta.app_label}_{self.model._meta.model_name}"
        custom = [
            path(
                "<path:object_id>/start/",
                self.admin_site.admin_view(self.start_view),
                name=f"{prefix}_start",
            ),
            path(
                "<path:object_id>/cancel/",
                self.admin_site.admin_view(self.cancel_view),
                name=f"{prefix}_cancel",
            ),
            path(
                "<path:object_id>/retry/",
                self.admin_site.admin_view(self.retry_view),
                name=f"{prefix}_retry",
            ),
            path(
                "<path:object_id>/progress/",
                self.admin_site.admin_view(self.progress_view),
                name=f"{prefix}_progress",
            ),
        ]
        return custom + super().get_urls()

    def _back(self, run: BackfillRun) -> HttpResponse:
        return redirect(reverse("admin:ingest_backfillrun_change", args=[run.pk]))

    def start_view(self, request: HttpRequest, object_id: str) -> HttpResponse:
        run = get_object_or_404(BackfillRun, pk=object_id)
        if request.method != "POST":
            return self._back(run)
        started = self._start(request, [run])
        if started:
            messages.success(request, "Backfill queued; this page refreshes itself.")
        return self._back(run)

    def cancel_view(self, request: HttpRequest, object_id: str) -> HttpResponse:
        run = get_object_or_404(BackfillRun, pk=object_id)
        if request.method != "POST":
            return self._back(run)
        if run.status != BackfillRun.Status.RUNNING:
            messages.warning(request, "Only a running backfill can be cancelled.")
        else:
            skipped = BackfillService().cancel(run)
            messages.success(request, f"Cancelled; {skipped} pending step(s) skipped.")
        return self._back(run)

    def retry_view(self, request: HttpRequest, object_id: str) -> HttpResponse:
        run = get_object_or_404(BackfillRun, pk=object_id)
        if request.method != "POST":
            return self._back(run)
        if run.status not in (BackfillRun.Status.DONE_WITH_ERRORS, BackfillRun.Status.CANCELLED):
            messages.warning(request, "Retry is available once the run has finished.")
            return self._back(run)
        steps = BackfillService().reset_failed(run)
        transaction.on_commit(lambda: [run_backfill_step.delay(str(s.id)) for s in steps])
        if not steps:
            messages.info(request, "No failed steps to retry.")
        else:
            messages.success(request, f"{len(steps)} failed step(s) queued again.")
        return self._back(run)

    def progress_view(self, request: HttpRequest, object_id: str) -> JsonResponse:
        run = get_object_or_404(BackfillRun, pk=object_id)
        return JsonResponse(BackfillService.summary(run))

    def _start(self, request: HttpRequest, runs: list[BackfillRun]) -> int:
        started = 0
        for run in runs:
            if run.status != BackfillRun.Status.PENDING:
                messages.warning(request, f"{run}: only a pending backfill can be started.")
                continue
            if not run.parts:
                messages.warning(request, f"{run}: choose at least one part.")
                continue
            transaction.on_commit(lambda run_id=str(run.pk): run_backfill.delay(run_id))
            started += 1
        return started

    @admin.action(description="Start selected backfills")
    def start_runs(self, request: HttpRequest, queryset) -> None:
        started = self._start(request, list(queryset))
        if started:
            messages.success(request, f"{started} backfill(s) queued.")

    @admin.action(description="Cancel selected running backfills")
    def cancel_runs(self, request: HttpRequest, queryset) -> None:
        count = 0
        for run in queryset.filter(status=BackfillRun.Status.RUNNING):
            BackfillService().cancel(run)
            count += 1
        messages.success(request, f"{count} backfill(s) cancelled.")


@admin.register(BackfillStep)
class BackfillStepAdmin(admin.ModelAdmin):
    list_display = (
        "kind",
        "target",
        "status",
        "attempts",
        "duration",
        "short_error",
        "finished_at",
        "run",
    )
    list_filter = ("status", "kind", "run")
    search_fields = ("instrument__ticker", "filing__accession", "error")
    readonly_fields = (
        "run",
        "kind",
        "instrument",
        "filing",
        "status",
        "attempts",
        "started_at",
        "finished_at",
        "result",
        "error",
        "log",
    )
    list_select_related = ("run", "instrument", "filing__instrument")
    ordering = ("-finished_at",)

    @admin.display(description="Target")
    def target(self, step: BackfillStep) -> str:
        return str(step.filing or step.instrument or "market-wide")

    @admin.display(description="Seconds")
    def duration(self, step: BackfillStep) -> str:
        seconds = step.duration_seconds
        return "—" if seconds is None else f"{seconds:.1f}"

    @admin.display(description="Error")
    def short_error(self, step: BackfillStep) -> str:
        return step.error[:80] if step.error else ""

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj=None) -> bool:
        return False
