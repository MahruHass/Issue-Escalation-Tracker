from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import models
from django.utils import timezone

User = get_user_model()


class Team(models.Model):
    name = models.CharField(max_length=120, unique=True)
    manager = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="managed_teams",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    members = models.ManyToManyField(
        User,
        through="TeamMembership",
        related_name="teams",
        blank=True,
    )

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Issue(models.Model):
    class Severity(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    class Status(models.TextChoices):
        NEW = "new", "New"
        IN_PROGRESS = "in_progress", "In Progress"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    title = models.CharField(max_length=200)
    description = models.TextField()
    severity = models.CharField(max_length=20, choices=Severity.choices, default=Severity.MEDIUM)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="created_issues")
    assignee = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_issues",
    )
    team = models.ForeignKey(
        Team,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="issues",
    )
    sla_hours = models.PositiveIntegerField(default=24)
    due_at = models.DateTimeField(editable=False)
    is_escalated = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.title} ({self.get_status_display()})"

    @property
    def is_overdue(self) -> bool:
        return timezone.now() > self.due_at and self.status not in {
            self.Status.RESOLVED,
            self.Status.CLOSED,
        }

    @classmethod
    def allowed_transitions(cls) -> dict[str, set[str]]:
        return {
            cls.Status.NEW.value: {cls.Status.IN_PROGRESS.value, cls.Status.CLOSED.value},
            cls.Status.IN_PROGRESS.value: {cls.Status.RESOLVED.value, cls.Status.CLOSED.value},
            cls.Status.RESOLVED.value: {cls.Status.CLOSED.value, cls.Status.IN_PROGRESS.value},
            cls.Status.CLOSED.value: set(),
        }

    def can_transition(self, next_status: str) -> bool:
        current = getattr(self.status, "value", self.status)
        target = getattr(next_status, "value", next_status)
        return target in self.allowed_transitions().get(current, set())

    def save(self, *args, **kwargs):
        if not self.due_at:
            self.due_at = timezone.now() + timedelta(hours=self.sla_hours)
        super().save(*args, **kwargs)


class EscalationEntry(models.Model):
    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, related_name="escalations")
    reason = models.TextField()
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="escalations")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Escalation for {self.issue_id} by {self.created_by_id}"


class IssueActivity(models.Model):
    class ActivityType(models.TextChoices):
        STATUS_CHANGE = "status_change", "Status Change"
        ESCALATION = "escalation", "Escalation"

    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, related_name="activities")
    activity_type = models.CharField(max_length=30, choices=ActivityType.choices)
    message = models.CharField(max_length=255)
    from_status = models.CharField(max_length=20, choices=Issue.Status.choices, blank=True)
    to_status = models.CharField(max_length=20, choices=Issue.Status.choices, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="issue_activities")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.activity_type} for issue {self.issue_id}"


class TeamMembership(models.Model):
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="team_memberships")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["team", "user"], name="unique_team_membership"),
        ]
        ordering = ["team__name", "user__username"]

    def __str__(self) -> str:
        return f"{self.user} in {self.team}"
