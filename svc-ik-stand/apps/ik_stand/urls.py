from django.urls import path

from . import views

urlpatterns = [
    path("bench/samples", views.SampleListView.as_view(), name="bench-samples"),
    path("bench/samples/<uuid:pk>", views.SampleDetailView.as_view(), name="bench-sample"),
    path("bench/samples/<uuid:pk>/audio", views.SampleAudioView.as_view(), name="bench-sample-audio"),
    path(
        "bench/samples/<uuid:pk>/transcribe",
        views.SampleTranscribeView.as_view(),
        name="bench-sample-transcribe",
    ),
    path("bench/configs", views.ConfigListView.as_view(), name="bench-configs"),
    path("bench/configs/<uuid:pk>", views.ConfigDetailView.as_view(), name="bench-config"),
    path("bench/runs", views.RunListView.as_view(), name="bench-runs"),
    path("bench/runs/<uuid:pk>", views.RunDetailView.as_view(), name="bench-run"),
    path("bench/matrix", views.MatrixView.as_view(), name="bench-matrix"),
    path("bench/matrix/export", views.MatrixExportView.as_view(), name="bench-matrix-export"),
    path("bench/models", views.EngineModelsView.as_view(), name="bench-models"),
]
