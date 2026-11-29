from django.contrib import admin

from .models import Ambiente, CategoriaPersonalizada, Chamado, Equipamento, Manutencao, Movimentacao, Perfil, PlantaFundo


@admin.register(Ambiente)
class AmbienteAdmin(admin.ModelAdmin):
    list_display = ("nome", "tipo")
    search_fields = ("nome",)


@admin.register(Equipamento)
class EquipamentoAdmin(admin.ModelAdmin):
    list_display = ("patrimonio", "nome", "categoria", "modelo", "status", "ambiente")
    list_filter = ("categoria", "status", "ambiente")
    search_fields = ("patrimonio", "nome", "modelo", "numero_serie")


@admin.register(Manutencao)
class ManutencaoAdmin(admin.ModelAdmin):
    list_display = ("equipamento", "data", "problema")
    search_fields = ("equipamento__patrimonio", "problema")


@admin.register(Movimentacao)
class MovimentacaoAdmin(admin.ModelAdmin):
    list_display = ("equipamento", "origem", "destino", "data")


@admin.register(Chamado)
class ChamadoAdmin(admin.ModelAdmin):
    list_display = ("id", "equipamento", "prioridade", "status", "aberto_por", "criado_em")
    list_filter = ("status", "prioridade")


@admin.register(CategoriaPersonalizada)
class CategoriaPersonalizadaAdmin(admin.ModelAdmin):
    list_display = ("nome", "valor", "cor")


@admin.register(Perfil)
class PerfilAdmin(admin.ModelAdmin):
    list_display = ("user", "papel")
    list_filter = ("papel",)


@admin.register(PlantaFundo)
class PlantaFundoAdmin(admin.ModelAdmin):
    list_display = ("id", "atualizado_em")
