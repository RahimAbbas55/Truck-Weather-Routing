from . import views
from django.urls import path

urlpatterns = [
    path("health", views.HealthView.as_view(), name="health"),
    path("autosuggest", views.AutosuggestView.as_view(), name="autosuggest"),
    path("plan", views.PlanView.as_view(), name="plan"),
]