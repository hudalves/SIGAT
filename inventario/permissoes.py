"""Perfis de acesso: administrador (tudo), técnico (cadastra, edita e atende chamados) e usuário (consulta e solicita manutenção)."""
from functools import wraps

from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse

from .models import Perfil


def papel_do_usuario(user):
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return Perfil.Papel.ADMIN
    perfil = getattr(user, "perfil", None)
    if perfil and perfil.papel in (Perfil.Papel.ADMIN, Perfil.Papel.TECNICO):
        return perfil.papel
    return Perfil.Papel.USUARIO  # inclui valores antigos que não existem mais


def e_editor(user):
    """Quem cadastra, edita, move, registra manutenção e atende chamados: técnico e administrador."""
    return papel_do_usuario(user) in (Perfil.Papel.ADMIN, Perfil.Papel.TECNICO)


def pode_ver_manutencao(user):
    """Histórico de manutenção e ação executada: só técnico e administrador."""
    return e_editor(user)


def e_admin(user):
    return papel_do_usuario(user) == Perfil.Papel.ADMIN


class EditorRequeridoMixin(UserPassesTestMixin):
    def test_func(self):
        return e_editor(self.request.user)


class AdminRequeridoMixin(UserPassesTestMixin):
    def test_func(self):
        return e_admin(self.request.user)


def editor_requerido(view):
    @wraps(view)
    def interna(request, *args, **kwargs):
        if not e_editor(request.user):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return interna


def admin_requerido(view):
    @wraps(view)
    def interna(request, *args, **kwargs):
        if not e_admin(request.user):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return interna


def admin_requerido_json(view):
    @wraps(view)
    def interna(request, *args, **kwargs):
        if not e_admin(request.user):
            return JsonResponse({"erro": "sem permissão"}, status=403)
        return view(request, *args, **kwargs)
    return interna


def editor_requerido_json(view):
    @wraps(view)
    def interna(request, *args, **kwargs):
        if not e_editor(request.user):
            return JsonResponse({"erro": "sem permissão"}, status=403)
        return view(request, *args, **kwargs)
    return interna
