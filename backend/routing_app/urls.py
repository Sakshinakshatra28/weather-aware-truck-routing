from django.urls import path

from .views import (
    CalculateRiskView,
    GenerateRoutesView,
    HealthCheckView,
    PlanRouteView,
    RecommendRoutesView,
    WeatherForecastView,
)

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="health-check"),
    path("plan-route/", PlanRouteView.as_view(), name="plan-route"),
    path("routes/generate/", GenerateRoutesView.as_view(), name="routes-generate"),
    path("routes/recommend/", RecommendRoutesView.as_view(), name="routes-recommend"),
    path("weather/forecast/", WeatherForecastView.as_view(), name="weather-forecast"),
    path("risk/calculate/", CalculateRiskView.as_view(), name="risk-calculate"),
]
