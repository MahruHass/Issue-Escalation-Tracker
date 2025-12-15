from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .forms import IssueForm
from .models import EscalationEntry, Issue, Team, TeamMembership

User = get_user_model()


class IssueModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="maker",
            password="pass12345",
        )

    def test_due_at_is_generated_on_create(self):
        issue = Issue.objects.create(
            title="Server latency",
            description="API latency above threshold",
            severity=Issue.Severity.HIGH,
            created_by=self.user,
            sla_hours=12,
        )
        self.assertIsNotNone(issue.due_at)

    def test_is_overdue_true_for_open_old_issue(self):
        issue = Issue.objects.create(
            title="DB alert",
            description="Replication lag",
            created_by=self.user,
            due_at=timezone.now() - timedelta(hours=1),
        )
        self.assertTrue(issue.is_overdue)

    def test_transition_rules(self):
        issue = Issue.objects.create(
            title="Disk warning",
            description="Disk 90%",
            created_by=self.user,
        )
        self.assertTrue(issue.can_transition(Issue.Status.IN_PROGRESS))
        self.assertFalse(issue.can_transition(Issue.Status.RESOLVED))


class IssueWorkflowViewTests(TestCase):
    def setUp(self):
        self.creator = User.objects.create_user(
            username="creator",
            password="pass12345",
        )
        self.worker = User.objects.create_user(
            username="worker",
            password="pass12345",
        )
        self.outsider = User.objects.create_user(
            username="outsider",
            password="pass12345",
        )
        self.team = Team.objects.create(name="Platform", manager=self.creator)
        TeamMembership.objects.create(team=self.team, user=self.worker)
        self.client.login(username="creator", password="pass12345")

    def test_login_required_for_dashboard(self):
        self.client.logout()
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_create_issue(self):
        response = self.client.post(
            reverse("issue-create"),
            {
                "title": "Payment API down",
                "description": "Checkout is failing",
                "severity": Issue.Severity.CRITICAL,
                "team": self.team.pk,
                "assignee": self.worker.pk,
                "sla_hours": 4,
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Issue.objects.count(), 1)
        issue = Issue.objects.get()
        self.assertEqual(issue.created_by, self.creator)

    def test_valid_status_transition(self):
        issue = Issue.objects.create(
            title="Queue lag",
            description="Delayed jobs",
            created_by=self.creator,
            assignee=self.worker,
            team=self.team,
        )
        response = self.client.post(
            reverse("issue-status", kwargs={"pk": issue.pk}),
            {"status": Issue.Status.IN_PROGRESS.value},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        issue.refresh_from_db()
        self.assertEqual(issue.status, Issue.Status.IN_PROGRESS)

    def test_invalid_status_transition_blocked(self):
        issue = Issue.objects.create(
            title="Cache drift",
            description="Need cache warmup",
            created_by=self.creator,
            team=self.team,
        )
        response = self.client.post(
            reverse("issue-status", kwargs={"pk": issue.pk}),
            {"status": Issue.Status.RESOLVED.value},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        issue.refresh_from_db()
        self.assertEqual(issue.status, Issue.Status.NEW)

    def test_escalation_creates_entry(self):
        issue = Issue.objects.create(
            title="Memory spike",
            description="Pod OOMKilled",
            created_by=self.creator,
            team=self.team,
        )
        response = self.client.post(
            reverse("issue-escalate", kwargs={"pk": issue.pk}),
            {"reason": "Customer impact exceeded SLA"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        issue.refresh_from_db()
        self.assertTrue(issue.is_escalated)
        self.assertEqual(EscalationEntry.objects.filter(issue=issue).count(), 1)

    def test_closed_issue_cannot_be_escalated(self):
        issue = Issue.objects.create(
            title="Closed issue",
            description="Should block escalations",
            created_by=self.creator,
            team=self.team,
            status=Issue.Status.CLOSED,
        )

        response = self.client.post(
            reverse("issue-escalate", kwargs={"pk": issue.pk}),
            {"reason": "Late discovery"},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Closed issues cannot be escalated.")
        self.assertEqual(EscalationEntry.objects.filter(issue=issue).count(), 0)

    def test_resolving_escalated_issue_clears_escalation_flag(self):
        issue = Issue.objects.create(
            title="Escalated then resolved",
            description="Escalation should clear on resolve",
            created_by=self.creator,
            team=self.team,
            status=Issue.Status.IN_PROGRESS,
            is_escalated=True,
            assignee=self.worker,
        )

        response = self.client.post(
            reverse("issue-status", kwargs={"pk": issue.pk}),
            {"status": Issue.Status.RESOLVED.value},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        issue.refresh_from_db()
        self.assertEqual(issue.status, Issue.Status.RESOLVED)
        self.assertFalse(issue.is_escalated)

    def test_create_issue_rejects_non_member_assignee(self):
        response = self.client.post(
            reverse("issue-create"),
            {
                "title": "Unauthorized assignment",
                "description": "Should fail validation",
                "severity": Issue.Severity.HIGH,
                "team": self.team.pk,
                "assignee": self.outsider.pk,
                "sla_hours": 4,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Select a valid choice. That choice is not one of the available choices.",
        )
        self.assertEqual(Issue.objects.count(), 0)

    def test_dashboard_supports_team_mine_and_overdue_filters(self):
        other_team = Team.objects.create(name="Payments", manager=self.creator)
        TeamMembership.objects.create(team=other_team, user=self.worker)

        mine_overdue = Issue.objects.create(
            title="Mine overdue",
            description="Assigned to creator and overdue",
            created_by=self.creator,
            assignee=self.creator,
            team=self.team,
            due_at=timezone.now() - timedelta(hours=1),
        )
        Issue.objects.create(
            title="Mine not overdue",
            description="Assigned to creator but not overdue",
            created_by=self.creator,
            assignee=self.creator,
            team=self.team,
            due_at=timezone.now() + timedelta(hours=2),
        )
        Issue.objects.create(
            title="Other team overdue",
            description="Should be excluded by team filter",
            created_by=self.creator,
            assignee=self.creator,
            team=other_team,
            due_at=timezone.now() - timedelta(hours=1),
        )

        response = self.client.get(
            reverse("dashboard"),
            {"team": self.team.pk, "mine": "true", "overdue": "true"},
        )

        self.assertEqual(response.status_code, 200)
        issues = response.context["issues"]
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].pk, mine_overdue.pk)

    def test_dashboard_is_paginated(self):
        for idx in range(11):
            Issue.objects.create(
                title=f"Paginated issue {idx}",
                description="Pagination test",
                created_by=self.creator,
                team=self.team,
                assignee=self.worker,
            )

        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["is_paginated"])
        self.assertEqual(len(response.context["issues"]), 10)


class TeamMembershipTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(username="manager", password="pass12345")
        self.member = User.objects.create_user(username="member", password="pass12345")
        self.team = Team.objects.create(name="Infra", manager=self.manager)

    def test_team_members_relation_works(self):
        TeamMembership.objects.create(team=self.team, user=self.member)
        self.assertIn(self.member, self.team.members.all())

    def test_membership_is_unique_per_team_and_user(self):
        TeamMembership.objects.create(team=self.team, user=self.member)
        with self.assertRaises(IntegrityError):
            TeamMembership.objects.create(team=self.team, user=self.member)

    def test_issue_form_filters_assignee_queryset_to_team_members(self):
        TeamMembership.objects.create(team=self.team, user=self.member)
        outsider = User.objects.create_user(
            username="outsider2",
            password="pass12345",
        )

        form = IssueForm(data={"team": self.team.pk})
        queryset = form.fields["assignee"].queryset

        self.assertIn(self.member, queryset)
        self.assertNotIn(outsider, queryset)
