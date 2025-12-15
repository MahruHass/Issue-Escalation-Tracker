from django import forms

from .models import EscalationEntry, Issue, Team


class IssueForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        team = self._resolve_team()
        assignee_field = self.fields["assignee"]

        if team:
            assignee_field.queryset = team.members.order_by("username")
            assignee_field.help_text = "Only members of the selected team can be assigned."
        else:
            assignee_field.help_text = "Select a team first to limit assignee choices."

    def _resolve_team(self):
        team_id = self.data.get("team")
        if not team_id and self.instance and self.instance.pk:
            return self.instance.team
        if not team_id:
            return None
        try:
            return Team.objects.get(pk=team_id)
        except (ValueError, Team.DoesNotExist):
            return None

    def clean(self):
        cleaned_data = super().clean()
        team = cleaned_data.get("team")
        assignee = cleaned_data.get("assignee")
        if team and assignee and not team.members.filter(pk=assignee.pk).exists():
            self.add_error("assignee", "Assignee must be a member of the selected team.")
        return cleaned_data

    class Meta:
        model = Issue
        fields = ["title", "description", "severity", "team", "assignee", "sla_hours"]


class IssueStatusForm(forms.Form):
    status = forms.ChoiceField(choices=Issue.Status.choices)


class EscalationForm(forms.ModelForm):
    class Meta:
        model = EscalationEntry
        fields = ["reason"]
        widgets = {
            "reason": forms.Textarea(attrs={"rows": 3}),
        }
