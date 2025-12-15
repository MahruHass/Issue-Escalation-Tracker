from django.urls import path

from .views import (
    DashboardView,
    IssueCreateView,
    IssueDetailView,
    IssueEscalateView,
    IssueUpdateStatusView,
    TeamListView,
)

urlpatterns = [
    path("", DashboardView.as_view(), name="dashboard"),
    path("issues/new/", IssueCreateView.as_view(), name="issue-create"),
    path("issues/<int:pk>/", IssueDetailView.as_view(), name="issue-detail"),
    path("issues/<int:pk>/status/", IssueUpdateStatusView.as_view(), name="issue-status"),
    path("issues/<int:pk>/escalate/", IssueEscalateView.as_view(), name="issue-escalate"),
    path("teams/", TeamListView.as_view(), name="team-list"),
]
