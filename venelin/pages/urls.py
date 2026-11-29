from django.contrib.flatpages.views import flatpage
from django.urls import path

urlpatterns = [
    path('<path:url>', flatpage),
    path('', flatpage, kwargs={'url': '/'}, name='home'),
]
