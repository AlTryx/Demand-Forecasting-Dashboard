from django.urls import path

from .viewsets import AccuracyView, SummaryView, TimelineView, TopProductsView

urlpatterns = [
    path("summary/", SummaryView.as_view(), name="analytics-summary"),
    path("timeline/", TimelineView.as_view(), name="analytics-timeline"),
    path("accuracy/", AccuracyView.as_view(), name="analytics-accuracy"),
    path("top-products/", TopProductsView.as_view(), name="analytics-top-products"),
]
