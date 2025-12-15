from django.contrib import admin

from .models import EscalationEntry, Issue, IssueActivity, Team, TeamMembership


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("name", "manager", "member_count", "created_at")
    search_fields = ("name",)

    @admin.display(description="Members")
    def member_count(self, obj):
        return obj.members.count()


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


@admin.register(TeamMembership)
class TeamMembershipAdmin(admin.ModelAdmin):
    list_display = ("team", "user", "created_at")
    list_filter = ("team",)
    search_fields = ("team__name", "user__username", "user__email")


@admin.register(IssueActivity)
class IssueActivityAdmin(admin.ModelAdmin):
    list_display = ("issue", "activity_type", "created_by", "created_at")
    list_filter = ("activity_type", "created_at")
    search_fields = ("issue__title", "message", "created_by__username")
