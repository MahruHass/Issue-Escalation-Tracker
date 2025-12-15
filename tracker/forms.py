from django import forms

from .models import EscalationEntry, Issue


class IssueForm(forms.ModelForm):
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
