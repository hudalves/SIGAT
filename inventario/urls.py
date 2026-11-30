from django.contrib.auth import views as auth_views
from django.urls import path
from django.views.generic import RedirectView

from . import views

app_name = "inventario"

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="inventario:planta"), name="home"),
    # acesso
    path("login/", auth_views.LoginView.as_view(template_name="inventario/login.html", redirect_authenticated_user=True), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("senha/", views.SenhaView.as_view(), name="senha"),
    path("usuarios/", views.UsuarioListView.as_view(), name="usuarios"),
    path("usuarios/novo/", views.UsuarioCreateView.as_view(), name="usuario_novo"),
    path("usuarios/<int:pk>/papel/", views.usuario_papel, name="usuario_papel"),
    path("usuarios/<int:pk>/ativo/", views.usuario_ativo, name="usuario_ativo"),
    # planta
    path("planta/", views.PlantaView.as_view(), name="planta"),
    path("planta/fundo/", views.PlantaFundoView.as_view(), name="planta_fundo"),
    path("planta/fundo/imagem/", views.planta_fundo_imagem, name="planta_fundo_imagem"),
    path("planta/fundo/remover/", views.planta_fundo_remover, name="planta_fundo_remover"),
    path("planta/ambiente/<int:pk>/posicao/", views.planta_ambiente_posicao, name="planta_ambiente_pos"),
    path("planta/equipamento/<int:pk>/posicao/", views.planta_equipamento_posicao, name="planta_equipamento_pos"),
    # ambientes
    path("ambientes/", views.AmbienteListView.as_view(), name="ambiente_lista"),
    path("ambientes/novo/", views.AmbienteCreateView.as_view(), name="ambiente_novo"),
    path("ambientes/<int:pk>/editar/", views.AmbienteUpdateView.as_view(), name="ambiente_editar"),
    path("ambientes/<int:pk>/excluir/", views.AmbienteExcluirView.as_view(), name="ambiente_excluir"),
    # categorias
    path("categorias/", views.CategoriaListView.as_view(), name="categoria_lista"),
    path("categorias/nova/", views.CategoriaCreateView.as_view(), name="categoria_nova"),
    path("categorias/<int:pk>/editar/", views.CategoriaUpdateView.as_view(), name="categoria_editar"),
    path("categorias/<int:pk>/excluir/", views.CategoriaExcluirView.as_view(), name="categoria_excluir"),
    # equipamentos
    path("equipamentos/", views.EquipamentoListView.as_view(), name="equipamento_lista"),
    path("equipamentos/exportar.csv", views.exportar_csv, name="equipamento_csv"),
    path("equipamentos/novo/", views.EquipamentoCreateView.as_view(), name="equipamento_novo"),
    path("equipamentos/<int:pk>/", views.EquipamentoDetailView.as_view(), name="equipamento_detalhe"),
    path("equipamentos/<int:pk>/editar/", views.EquipamentoUpdateView.as_view(), name="equipamento_editar"),
    path("equipamentos/<int:pk>/manutencao/nova/", views.ManutencaoCreateView.as_view(), name="manutencao_nova"),
    path("equipamentos/<int:pk>/mover/", views.EquipamentoMoverView.as_view(), name="equipamento_mover"),
    path("equipamentos/<int:pk>/estoque/", views.EquipamentoEstoqueView.as_view(), name="equipamento_estoque"),
    path("equipamentos/<int:pk>/retirar-estoque/", views.EquipamentoRetirarEstoqueView.as_view(), name="equipamento_retirar_estoque"),
    path("equipamentos/<int:pk>/inativar/", views.EquipamentoInativarView.as_view(), name="equipamento_inativar"),
    path("equipamentos/<int:pk>/excluir/", views.EquipamentoExcluirView.as_view(), name="equipamento_excluir"),
    path("equipamentos/<int:pk>/chamado/novo/", views.ChamadoCreateView.as_view(), name="chamado_novo"),
    # chamados
    path("chamados/", views.ChamadoListView.as_view(), name="chamado_lista"),
    path("chamados/<int:pk>/", views.ChamadoDetailView.as_view(), name="chamado_detalhe"),
    path("chamados/<int:pk>/iniciar/", views.chamado_iniciar, name="chamado_iniciar"),
    path("chamados/<int:pk>/concluir/", views.chamado_concluir, name="chamado_concluir"),
    path("chamados/<int:pk>/cancelar/", views.chamado_cancelar, name="chamado_cancelar"),
]
