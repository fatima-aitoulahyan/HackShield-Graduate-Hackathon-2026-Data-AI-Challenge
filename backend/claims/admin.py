from django.contrib import admin
from .models import Claim, ClaimImage, Document


class DocumentInline(admin.TabularInline):
    model = Document
    extra = 0


class ImageInline(admin.TabularInline):
    model = ClaimImage
    extra = 0


@admin.register(Claim)
class ClaimAdmin(admin.ModelAdmin):
    list_display = ("claim_id", "accident_date", "location", "status", "created_at")
    list_filter = ("status",)
    inlines = [DocumentInline, ImageInline]


from .models import AuditLog, ClaimAnalysis  # noqa: E402


@admin.register(ClaimAnalysis)
class ClaimAnalysisAdmin(admin.ModelAdmin):
    list_display = ("claim", "run_status", "decision", "updated_at")
    list_filter = ("run_status", "decision")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("claim", "step", "status", "duration_ms", "created_at")
    list_filter = ("status", "step")
