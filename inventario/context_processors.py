from .models import Perfil
from .permissoes import e_admin, e_editor, papel_do_usuario, pode_ver_manutencao


def permissoes(request):
    """Expõe o perfil de acesso aos templates (para mostrar ou esconder botões)."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    papel = papel_do_usuario(user)
    return {
        "papel": papel,
        "papel_label": dict(Perfil.Papel.choices).get(papel, ""),
        "pode_editar": e_editor(user),
        "pode_excluir": e_editor(user),  # equipamentos: técnico e administrador
        "pode_excluir_estrutura": e_admin(user),  # ambientes e categorias: só administrador
        "pode_ver_manutencao": pode_ver_manutencao(user),
        "e_admin": e_admin(user),
    }
