"""Configuração principal das rotas do SIGTEC."""

from django.contrib import admin
from django.urls import include, path

# Rotas de Cada URL
urlpatterns = [
    path('admin/', admin.site.urls),
    # path('', include('contratos.urls')),
    path('', include('pessoas.urls')),
]
