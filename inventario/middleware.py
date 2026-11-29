from urllib.parse import quote

from django.conf import settings
from django.shortcuts import redirect, resolve_url

PUBLICAS = ("/login/", "/static/", "/admin/")


class LoginObrigatorioMiddleware:
    """Exige login em todas as páginas, exceto login, arquivos estáticos e /admin/."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.user.is_authenticated and not request.path.startswith(PUBLICAS):
            return redirect(f"{resolve_url(settings.LOGIN_URL)}?next={quote(request.get_full_path())}")
        return self.get_response(request)
