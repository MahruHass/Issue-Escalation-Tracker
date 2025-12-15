from django.contrib import admin

from .models import EscalationEntry, Issue, Team


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("name", "manager", "created_at")
    search_fields = ("name",)


@admin.register(Issue)
class IssueAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "severity",
        "status",
        "is_escalated",
        "created_by",
        "assignee",
        "due_at",
    )
    list_filter = ("severity", "status", "is_escalated", "team")
    search_fields = ("title", "description")


@admin.register(EscalationEntry)
class EscalationEntryAdmin(admin.ModelAdmin):
    list_display = ("issue", "created_by", "created_at")
    search_fields = ("issue__title", "reason")
