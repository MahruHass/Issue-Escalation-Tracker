from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, ListView

from .forms import EscalationForm, IssueForm, IssueStatusForm
from .models import EscalationEntry, Issue, IssueActivity, Team


class DashboardView(LoginRequiredMixin, ListView):
    template_name = "tracker/dashboard.html"
    model = Issue
    context_object_name = "issues"
    paginate_by = 10

    def get_queryset(self):
        qs = (
            Issue.objects.select_related("team", "assignee", "created_by")
            .prefetch_related("escalations")
            .all()
        )

        query = self.request.GET.get("q")
        status = self.request.GET.get("status")
        severity = self.request.GET.get("severity")
        escalated = self.request.GET.get("escalated")
        team = self.request.GET.get("team")
        mine = self.request.GET.get("mine")
        overdue = self.request.GET.get("overdue")

        if query:
            qs = qs.filter(Q(title__icontains=query) | Q(description__icontains=query))
        if status:
            qs = qs.filter(status=status)
        if severity:
            qs = qs.filter(severity=severity)
        if escalated in {"true", "false"}:
            qs = qs.filter(is_escalated=(escalated == "true"))
        if team:
            qs = qs.filter(team_id=team)
        if mine == "true":
            qs = qs.filter(assignee=self.request.user)
        if overdue == "true":
            qs = qs.exclude(status__in=[Issue.Status.RESOLVED, Issue.Status.CLOSED]).filter(
                due_at__lt=timezone.now()
            )

        return qs.order_by("-is_escalated", "due_at", "-created_at")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        filtered_qs = self.object_list
        context["severity_choices"] = Issue.Severity.choices
        context["status_choices"] = Issue.Status.choices
        context["teams"] = Team.objects.all()
        context["stats_total"] = filtered_qs.count()
        context["stats_open"] = filtered_qs.exclude(
            status__in=[Issue.Status.RESOLVED, Issue.Status.CLOSED]
        ).count()
        context["stats_escalated"] = filtered_qs.filter(is_escalated=True).count()
        context["stats_overdue"] = filtered_qs.exclude(
            status__in=[Issue.Status.RESOLVED, Issue.Status.CLOSED]
        ).filter(due_at__lt=timezone.now()).count()
        return context


class IssueCreateView(LoginRequiredMixin, CreateView):
    template_name = "tracker/issue_form.html"
    model = Issue
    form_class = IssueForm

    def form_valid(self, form):
        issue = form.save(commit=False)
        issue.created_by = self.request.user
        issue.save()
        messages.success(self.request, "Issue created successfully.")
        return redirect("issue-detail", pk=issue.pk)


class IssueDetailView(LoginRequiredMixin, DetailView):
    template_name = "tracker/issue_detail.html"
    model = Issue
    context_object_name = "issue"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["status_form"] = IssueStatusForm(initial={"status": self.object.status})
        context["escalation_form"] = EscalationForm()
        context["activities"] = self.object.activities.select_related("created_by")
        return context


class IssueUpdateStatusView(LoginRequiredMixin, View):
    def post(self, request, pk):
        issue = get_object_or_404(Issue, pk=pk)
        form = IssueStatusForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Invalid status update.")
            return HttpResponseRedirect(reverse("issue-detail", kwargs={"pk": issue.pk}))

        next_status = form.cleaned_data["status"]
        if not issue.can_transition(next_status):
            messages.error(request, "This status transition is not allowed.")
            return HttpResponseRedirect(reverse("issue-detail", kwargs={"pk": issue.pk}))

        previous_status = issue.status
        previous_label = issue.get_status_display()
        clear_escalation = issue.is_escalated and next_status in {
            Issue.Status.RESOLVED,
            Issue.Status.CLOSED,
        }
        issue.status = next_status
        if clear_escalation:
            issue.is_escalated = False
        issue.save()
        IssueActivity.objects.create(
            issue=issue,
            activity_type=IssueActivity.ActivityType.STATUS_CHANGE,
            message=f"Status changed from {previous_label} to {issue.get_status_display()}",
            from_status=previous_status,
            to_status=next_status,
            created_by=request.user,
        )
        messages.success(request, "Issue status updated.")
        return HttpResponseRedirect(reverse("issue-detail", kwargs={"pk": issue.pk}))


class IssueEscalateView(LoginRequiredMixin, View):
    def post(self, request, pk):
        issue = get_object_or_404(Issue, pk=pk)
        if issue.status == Issue.Status.CLOSED:
            messages.error(request, "Closed issues cannot be escalated.")
            return HttpResponseRedirect(reverse("issue-detail", kwargs={"pk": issue.pk}))

        form = EscalationForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Escalation reason is required.")
            return HttpResponseRedirect(reverse("issue-detail", kwargs={"pk": issue.pk}))

        EscalationEntry.objects.create(
            issue=issue,
            reason=form.cleaned_data["reason"],
            created_by=request.user,
        )
        IssueActivity.objects.create(
            issue=issue,
            activity_type=IssueActivity.ActivityType.ESCALATION,
            message=f"Issue escalated: {form.cleaned_data['reason'][:120]}",
            created_by=request.user,
        )
        issue.is_escalated = True
        issue.save(update_fields=["is_escalated", "updated_at"])

        messages.success(request, "Issue escalated.")
        return HttpResponseRedirect(reverse("issue-detail", kwargs={"pk": issue.pk}))


class TeamListView(LoginRequiredMixin, ListView):
    template_name = "tracker/team_list.html"
    model = Team
    context_object_name = "teams"
