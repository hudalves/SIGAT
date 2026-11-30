from io import StringIO
import json
import os
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import (
    Ambiente, CategoriaPersonalizada, Chamado, Equipamento, Manutencao, Movimentacao, Perfil, PlantaFundo,
)

User = get_user_model()
SENHA = "senha-de-teste-123"


def criar_usuario(username, papel=Perfil.Papel.USUARIO):
    usuario = User.objects.create_user(username, password=SENHA)
    Perfil.objects.filter(user=usuario).update(papel=papel)
    return usuario


class BaseTestCase(TestCase):
    """Todas as telas exigem login: os testes entram como administrador, salvo quando dito o contrário."""

    def setUp(self):
        self.admin = criar_usuario("admin_teste", Perfil.Papel.ADMIN)
        self.client.force_login(self.admin)

    def entrar_como(self, papel):
        usuario = criar_usuario(f"usuario_{papel}", papel)
        self.client.force_login(usuario)
        return usuario


def criar_ambiente(nome="Atendimento 1"):
    return Ambiente.objects.create(nome=nome, tipo=Ambiente.Tipo.ATENDIMENTO)


def dados_equipamento(ambiente, **extra):
    dados = {
        "patrimonio": "ca01",
        "nome": "PC Balcão",
        "categoria": Equipamento.Categoria.COMPUTADOR,
        "fabricante": "Dell",
        "modelo": "OptiPlex 3080",
        "numero_serie": "ABC123",
        "status": Equipamento.Status.EM_USO,
        "ambiente": ambiente.pk,
        "observacoes": "",
    }
    dados.update(extra)
    return dados


class AmbienteTests(BaseTestCase):  # US01
    def test_cadastra_ambiente(self):
        resp = self.client.post(reverse("inventario:ambiente_novo"), {"nome": "Recepção", "tipo": "setor", "descricao": ""})
        self.assertRedirects(resp, reverse("inventario:ambiente_lista"))
        self.assertTrue(Ambiente.objects.filter(nome="Recepção").exists())

    def test_impede_nome_vazio(self):
        resp = self.client.post(reverse("inventario:ambiente_novo"), {"nome": "   ", "tipo": "setor", "descricao": ""})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Ambiente.objects.count(), 0)

    def test_lista_ambientes(self):
        criar_ambiente("Sala TI")
        resp = self.client.get(reverse("inventario:ambiente_lista"))
        self.assertContains(resp, "Sala TI")


class EquipamentoTests(BaseTestCase):  # US02, US03, US04
    def setUp(self):
        super().setUp()
        self.amb = criar_ambiente()

    def test_cadastra_equipamento_e_normaliza_patrimonio(self):
        resp = self.client.post(reverse("inventario:equipamento_novo"), dados_equipamento(self.amb))
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Equipamento.objects.get().patrimonio, "CA01")

    def test_campos_obrigatorios(self):
        resp = self.client.post(reverse("inventario:equipamento_novo"), dados_equipamento(self.amb, modelo=""))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Equipamento.objects.count(), 0)

    def test_patrimonio_unico(self):
        self.client.post(reverse("inventario:equipamento_novo"), dados_equipamento(self.amb))
        self.client.post(reverse("inventario:equipamento_novo"), dados_equipamento(self.amb))
        self.assertEqual(Equipamento.objects.count(), 1)

    def test_busca_por_patrimonio_modelo_e_categoria(self):
        self.client.post(reverse("inventario:equipamento_novo"), dados_equipamento(self.amb))
        url = reverse("inventario:equipamento_lista")
        for termo in ("CA01", "optiplex", "computador"):
            self.assertContains(self.client.get(url, {"q": termo}), "CA01")
        self.assertNotContains(self.client.get(url, {"q": "impressora"}), "CA01")

    def test_edita_equipamento(self):
        eq = Equipamento.objects.create(**{**dados_equipamento(self.amb), "ambiente": self.amb, "patrimonio": "CA02"})
        dados = dados_equipamento(self.amb, patrimonio="CA02", modelo="Novo Modelo")
        self.client.post(reverse("inventario:equipamento_editar", args=[eq.pk]), dados)
        eq.refresh_from_db()
        self.assertEqual(eq.modelo, "Novo Modelo")

    def test_inativar_exige_confirmacao_e_nao_exclui(self):
        eq = Equipamento.objects.create(**{**dados_equipamento(self.amb), "ambiente": self.amb, "patrimonio": "CA03"})
        url = reverse("inventario:equipamento_inativar", args=[eq.pk])
        self.assertContains(self.client.get(url), "Confirmar")  # GET só mostra a confirmação
        eq.refresh_from_db()
        self.assertFalse(eq.esta_inativo)
        self.client.post(url)
        eq.refresh_from_db()
        self.assertTrue(eq.esta_inativo)
        self.assertEqual(Equipamento.objects.count(), 1)  # registro mantido

    def test_inativos_ficam_ocultos_por_padrao(self):
        Equipamento.objects.create(**{**dados_equipamento(self.amb), "ambiente": self.amb, "patrimonio": "CA04", "status": "inativo"})
        url = reverse("inventario:equipamento_lista")
        self.assertNotContains(self.client.get(url), "CA04")
        self.assertContains(self.client.get(url, {"inativos": "1"}), "CA04")


class PlantaTests(BaseTestCase):  # função principal: planta 2D interativa
    def setUp(self):
        super().setUp()
        self.amb = Ambiente.objects.create(
            nome="Recepcao", tipo="setor", planta_x=5, planta_y=10, planta_largura=40, planta_altura=40
        )
        self.outro = Ambiente.objects.create(nome="Sala TI", tipo="sala", planta_x=50, planta_y=10, planta_largura=40, planta_altura=40)
        self.eq = Equipamento.objects.create(**{**dados_equipamento(self.amb), "ambiente": self.amb, "patrimonio": "CA10"})

    def post_json(self, url, corpo):
        return self.client.post(url, data=json.dumps(corpo), content_type="application/json")

    def test_planta_entrega_dados_de_ambientes_e_equipamentos(self):
        resp = self.client.get(reverse("inventario:planta"))
        self.assertEqual(resp.status_code, 200)
        dados = resp.context["dados"]
        self.assertEqual({a["nome"] for a in dados["ambientes"]}, {"Recepcao", "Sala TI"})
        self.assertEqual([e["patrimonio"] for e in dados["equipamentos"]], ["CA10"])
        self.assertContains(resp, 'id="planta"')

    def test_planta_nao_inclui_inativos(self):
        self.eq.status = Equipamento.Status.INATIVO
        self.eq.save()
        resp = self.client.get(reverse("inventario:planta"))
        self.assertEqual(resp.context["dados"]["equipamentos"], [])

    def test_ambiente_sem_posicao_recebe_posicao_automatica(self):
        Ambiente.objects.create(nome="Deposito", tipo="deposito")
        resp = self.client.get(reverse("inventario:planta"))
        dep = [a for a in resp.context["dados"]["ambientes"] if a["nome"] == "Deposito"][0]
        self.assertIsNotNone(dep["x"])
        self.assertGreaterEqual(dep["w"], 5)

    def test_salva_posicao_do_ambiente(self):
        url = reverse("inventario:planta_ambiente_pos", args=[self.amb.pk])
        resp = self.post_json(url, {"x": 10, "y": 20, "largura": 30, "altura": 25})
        self.assertEqual(resp.status_code, 200)
        self.amb.refresh_from_db()
        self.assertEqual((self.amb.planta_x, self.amb.planta_y, self.amb.planta_largura, self.amb.planta_altura), (10, 20, 30, 25))

    def test_rejeita_posicao_do_ambiente_fora_da_planta(self):
        url = reverse("inventario:planta_ambiente_pos", args=[self.amb.pk])
        self.assertEqual(self.post_json(url, {"x": 80, "y": 20, "largura": 40, "altura": 25}).status_code, 400)
        self.assertEqual(self.post_json(url, {"x": "a"}).status_code, 400)

    def test_salva_posicao_do_equipamento(self):
        url = reverse("inventario:planta_equipamento_pos", args=[self.eq.pk])
        resp = self.post_json(url, {"x": 40.5, "y": 60})
        self.assertEqual(resp.status_code, 200)
        self.eq.refresh_from_db()
        self.assertEqual((self.eq.planta_x, self.eq.planta_y), (40.5, 60))
        self.assertEqual(self.eq.ambiente, self.amb)

    def test_mover_equipamento_para_outro_ambiente_atualiza_localizacao(self):
        url = reverse("inventario:planta_equipamento_pos", args=[self.eq.pk])
        resp = self.post_json(url, {"x": 30, "y": 30, "ambiente": self.outro.pk})
        self.assertEqual(resp.status_code, 200)
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.ambiente, self.outro)

    def test_rejeita_posicao_invalida_do_equipamento(self):
        url = reverse("inventario:planta_equipamento_pos", args=[self.eq.pk])
        self.assertEqual(self.post_json(url, {"x": 150, "y": 10}).status_code, 400)
        self.assertEqual(self.post_json(url, {"x": 10, "y": 10, "ambiente": 9999}).status_code, 400)

    def test_endpoints_de_posicao_aceitam_apenas_post(self):
        self.assertEqual(self.client.get(reverse("inventario:planta_equipamento_pos", args=[self.eq.pk])).status_code, 405)

    def test_valida_posicao_fora_da_planta_no_formulario(self):
        resp = self.client.post(reverse("inventario:ambiente_novo"), {
            "nome": "Fora", "tipo": "sala", "descricao": "",
            "planta_x": 80, "planta_y": 10, "planta_largura": 40, "planta_altura": 20,
        })
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Ambiente.objects.filter(nome="Fora").exists())

    def test_posicao_incompleta_e_rejeitada_no_formulario(self):
        resp = self.client.post(reverse("inventario:ambiente_novo"), {
            "nome": "Parcial", "tipo": "sala", "descricao": "", "planta_x": 10,
        })
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Ambiente.objects.filter(nome="Parcial").exists())


class ExportarCsvTests(BaseTestCase):  # US10
    def setUp(self):
        super().setUp()
        self.amb = criar_ambiente("Recepção")
        Equipamento.objects.create(**{**dados_equipamento(self.amb), "ambiente": self.amb, "patrimonio": "CA01"})
        Equipamento.objects.create(**{
            **dados_equipamento(self.amb), "ambiente": self.amb, "patrimonio": "CA02",
            "categoria": Equipamento.Categoria.MONITOR, "modelo": "24MK430H", "nome": "=1+1",
        })
        Equipamento.objects.create(**{
            **dados_equipamento(self.amb), "ambiente": self.amb, "patrimonio": "CA03", "status": "inativo",
        })

    def baixar(self, **params):
        resp = self.client.get(reverse("inventario:equipamento_csv"), params)
        self.assertEqual(resp.status_code, 200)
        return resp, resp.content.decode("utf-8-sig").splitlines()

    def test_cabecalho_bom_e_tipo_de_arquivo(self):
        resp, linhas = self.baixar()
        self.assertTrue(resp.content.startswith(b"\xef\xbb\xbf"))  # BOM para o Excel
        self.assertIn("text/csv", resp["Content-Type"])
        self.assertIn("attachment", resp["Content-Disposition"])
        self.assertTrue(linhas[0].startswith("Patrimônio;Nome;Categoria"))

    def test_exporta_ativos_e_oculta_inativos_por_padrao(self):
        _, linhas = self.baixar()
        texto = "\n".join(linhas)
        self.assertIn("CA01", texto)
        self.assertIn("Recepção", texto)
        self.assertNotIn("CA03", texto)

    def test_inclui_inativos_quando_pedido(self):
        _, linhas = self.baixar(inativos="1")
        self.assertIn("CA03", "\n".join(linhas))

    def test_respeita_busca_e_categoria(self):
        _, linhas = self.baixar(q="24MK")
        self.assertEqual(len(linhas), 2)  # cabeçalho + 1 linha
        _, linhas = self.baixar(categoria="monitor")
        self.assertEqual(len(linhas), 2)

    def test_protege_contra_injecao_de_formula(self):
        _, linhas = self.baixar(q="CA02")
        self.assertIn("'=1+1", linhas[1])


class CriteriosPlantaTests(BaseTestCase):  # critérios de aceite US05, US06 e US07
    def setUp(self):
        super().setUp()
        self.amb = Ambiente.objects.create(nome="Recepção", tipo="setor", planta_x=5, planta_y=10, planta_largura=40, planta_altura=40)
        self.vazio = Ambiente.objects.create(nome="Depósito", tipo="deposito", planta_x=50, planta_y=10, planta_largura=40, planta_altura=40)
        self.eq = Equipamento.objects.create(**{
            **dados_equipamento(self.amb), "ambiente": self.amb, "patrimonio": "CA20",
            "numero_serie": "SN-XYZ-99", "observacoes": "Teclado trocado em outubro",
        })

    def test_us05_planta_identifica_ambientes_e_ambiente_sem_ativos(self):
        dados = self.client.get(reverse("inventario:planta")).context["dados"]
        nomes = {a["nome"] for a in dados["ambientes"]}
        self.assertEqual(nomes, {"Recepção", "Depósito"})
        deposito = [a for a in dados["ambientes"] if a["nome"] == "Depósito"][0]
        self.assertEqual([e for e in dados["equipamentos"] if e["ambiente"] == deposito["id"]], [])

    def test_us06_ativos_do_ambiente_com_link_para_a_ficha(self):
        dados = self.client.get(reverse("inventario:planta")).context["dados"]
        itens = [e for e in dados["equipamentos"] if e["ambiente"] == self.amb.pk]
        self.assertEqual([e["patrimonio"] for e in itens], ["CA20"])
        self.assertEqual(itens[0]["url"], reverse("inventario:equipamento_detalhe", args=[self.eq.pk]))

    def test_us07_planta_entrega_todos_os_campos_da_ficha(self):
        dados = self.client.get(reverse("inventario:planta")).context["dados"]
        e = dados["equipamentos"][0]
        for campo in ("patrimonio", "categoria_label", "fabricante", "modelo", "numero_serie", "status_label", "ambiente", "observacoes"):
            self.assertIn(campo, e)
        self.assertEqual(e["numero_serie"], "SN-XYZ-99")
        self.assertEqual(e["observacoes"], "Teclado trocado em outubro")

    def test_us07_ficha_mostra_todos_os_campos(self):
        resp = self.client.get(reverse("inventario:equipamento_detalhe", args=[self.eq.pk]))
        for texto in ("CA20", "Dell", "OptiPlex 3080", "SN-XYZ-99", "Em uso", "Recepção", "Teclado trocado em outubro"):
            self.assertContains(resp, texto)


class ManutencaoTests(BaseTestCase):  # US08
    def setUp(self):
        super().setUp()
        self.amb = criar_ambiente("Sala TI")
        self.eq = Equipamento.objects.create(**{**dados_equipamento(self.amb), "ambiente": self.amb, "patrimonio": "CA30"})
        self.outro = Equipamento.objects.create(**{**dados_equipamento(self.amb), "ambiente": self.amb, "patrimonio": "CA31"})
        self.url = reverse("inventario:manutencao_nova", args=[self.eq.pk])

    def dados(self, **extra):
        from django.utils import timezone
        base = {"data": timezone.localdate().isoformat(), "problema": "Não liga", "acao": "Troca da fonte", "observacao": ""}
        base.update(extra)
        return base

    def test_registra_manutencao_e_mostra_na_ficha(self):
        resp = self.client.post(self.url, self.dados())
        self.assertRedirects(resp, self.eq.get_absolute_url())
        self.assertEqual(self.eq.manutencoes.count(), 1)
        ficha = self.client.get(self.eq.get_absolute_url())
        self.assertContains(ficha, "Não liga")
        self.assertContains(ficha, "Troca da fonte")

    def test_historico_fica_vinculado_ao_ativo(self):
        self.client.post(self.url, self.dados())
        self.assertNotContains(self.client.get(self.outro.get_absolute_url()), "Troca da fonte")

    def test_rejeita_data_futura(self):
        from datetime import timedelta
        from django.utils import timezone
        futuro = (timezone.localdate() + timedelta(days=3)).isoformat()
        self.assertEqual(self.client.post(self.url, self.dados(data=futuro)).status_code, 200)
        self.assertEqual(self.eq.manutencoes.count(), 0)

    def test_exige_problema_e_acao(self):
        self.client.post(self.url, self.dados(problema="   "))
        self.client.post(self.url, self.dados(acao=""))
        self.assertEqual(self.eq.manutencoes.count(), 0)

    def test_historico_mais_recente_primeiro(self):
        self.client.post(self.url, self.dados(data="2026-01-10", problema="Antigo"))
        self.client.post(self.url, self.dados(data="2026-03-10", problema="Recente"))
        problemas = [m.problema for m in self.eq.manutencoes.all()]
        self.assertEqual(problemas, ["Recente", "Antigo"])

    def test_sem_manutencao_mostra_mensagem_de_vazio(self):
        self.assertContains(self.client.get(self.eq.get_absolute_url()), "Nenhuma manutenção registrada")


class MovimentacaoTests(BaseTestCase):  # US09
    def setUp(self):
        super().setUp()
        self.origem = criar_ambiente("Recepção")
        self.destino = criar_ambiente("Sala TI")
        self.eq = Equipamento.objects.create(**{
            **dados_equipamento(self.origem), "ambiente": self.origem, "patrimonio": "CA40",
            "planta_x": 30, "planta_y": 40,
        })
        self.url = reverse("inventario:equipamento_mover", args=[self.eq.pk])

    def test_move_atualiza_localizacao_e_registra_historico(self):
        resp = self.client.post(self.url, {"destino": self.destino.pk, "observacao": "Troca de setor"})
        self.assertRedirects(resp, self.eq.get_absolute_url())
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.ambiente, self.destino)
        mov = self.eq.movimentacoes.get()
        self.assertEqual((mov.origem, mov.destino, mov.observacao), (self.origem, self.destino, "Troca de setor"))
        self.assertIsNotNone(mov.data)

    def test_move_zera_posicao_antiga_na_planta(self):
        self.client.post(self.url, {"destino": self.destino.pk})
        self.eq.refresh_from_db()
        self.assertIsNone(self.eq.planta_x)

    def test_ambiente_atual_nao_e_aceito_como_destino(self):
        resp = self.client.post(self.url, {"destino": self.origem.pk})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.eq.movimentacoes.count(), 0)

    def test_historico_aparece_na_ficha(self):
        self.client.post(self.url, {"destino": self.destino.pk})
        ficha = self.client.get(self.eq.get_absolute_url())
        self.assertContains(ficha, "Recepção")
        self.assertContains(ficha, "Sala TI")

    def test_mover_na_planta_tambem_registra_movimentacao(self):
        url = reverse("inventario:planta_equipamento_pos", args=[self.eq.pk])
        resp = self.client.post(url, data=json.dumps({"x": 20, "y": 20, "ambiente": self.destino.pk}), content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.ambiente, self.destino)
        self.assertEqual((self.eq.planta_x, self.eq.planta_y), (20, 20))
        self.assertEqual(self.eq.movimentacoes.count(), 1)

    def test_posicionar_no_mesmo_ambiente_nao_registra_movimentacao(self):
        url = reverse("inventario:planta_equipamento_pos", args=[self.eq.pk])
        self.client.post(url, data=json.dumps({"x": 50, "y": 50, "ambiente": self.origem.pk}), content_type="application/json")
        self.assertEqual(self.eq.movimentacoes.count(), 0)

    def test_trocar_ambiente_na_edicao_registra_movimentacao(self):
        dados = dados_equipamento(self.destino, patrimonio="CA40")
        self.client.post(reverse("inventario:equipamento_editar", args=[self.eq.pk]), dados)
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.ambiente, self.destino)
        mov = self.eq.movimentacoes.get()
        self.assertEqual((mov.origem, mov.destino), (self.origem, self.destino))


class VisualTests(BaseTestCase):  # US11 — visual (sem quebrar funcionalidade)
    def setUp(self):
        super().setUp()
        self.amb = criar_ambiente("Recepção")
        Equipamento.objects.create(**{**dados_equipamento(self.amb), "ambiente": self.amb, "patrimonio": "CA50"})
        Equipamento.objects.create(**{**dados_equipamento(self.amb), "ambiente": self.amb, "patrimonio": "CA51", "status": "manutencao"})
        Equipamento.objects.create(**{**dados_equipamento(self.amb), "ambiente": self.amb, "patrimonio": "CA52", "status": "inativo"})

    def test_planta_mostra_resumo_sem_contar_inativos(self):
        resumo = self.client.get(reverse("inventario:planta")).context["resumo"]
        self.assertEqual(resumo, {"ambientes": 1, "ativos": 2, "em_uso": 1, "estoque": 0, "manutencao": 1, "chamados": 0})

    def test_menu_marca_a_pagina_atual(self):
        resp = self.client.get(reverse("inventario:equipamento_lista"))
        self.assertContains(resp, 'class="ativo"><i class="ico i-eq"></i>Equipamentos')
        self.assertNotContains(resp, 'class="ativo"><i class="ico i-planta"></i>Planta')

    def test_status_aparece_como_badge_na_lista(self):
        self.assertContains(self.client.get(reverse("inventario:equipamento_lista")), "badge st-manutencao")

    def test_planta_entrega_tipo_e_status_para_o_visual(self):
        dados = self.client.get(reverse("inventario:planta")).context["dados"]
        self.assertEqual(dados["ambientes"][0]["tipo_valor"], "atendimento")
        self.assertIn("status", dados["equipamentos"][0])


# ===================== Acesso, perfis, categorias, chamados e exclusão =====================

def novo_equipamento(ambiente, patrimonio="CA90", **extra):
    return Equipamento.objects.create(**{**dados_equipamento(ambiente), "ambiente": ambiente, "patrimonio": patrimonio, **extra})


class AcessoTests(TestCase):  # login e cadastro (sem usuário logado de início)
    def test_paginas_exigem_login(self):
        for nome in ("planta", "equipamento_lista", "ambiente_lista", "chamado_lista", "categoria_lista", "equipamento_csv"):
            resp = self.client.get(reverse(f"inventario:{nome}"))
            self.assertEqual(resp.status_code, 302, nome)
            self.assertIn("/login/", resp["Location"])

    def test_api_da_planta_exige_login(self):
        resp = self.client.post(reverse("inventario:planta_ambiente_pos", args=[1]), data="{}", content_type="application/json")
        self.assertEqual(resp.status_code, 302)

    def test_pagina_de_login_e_publica(self):
        self.assertEqual(self.client.get(reverse("inventario:login")).status_code, 200)

    def test_nao_existe_cadastro_publico(self):
        resp = self.client.get("/cadastro/")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login/", resp["Location"])

    def test_login_com_senha_correta_vai_para_a_planta(self):
        criar_usuario("maria")
        resp = self.client.post(reverse("inventario:login"), {"username": "maria", "password": SENHA})
        self.assertRedirects(resp, reverse("inventario:planta"))

    def test_login_com_senha_errada_nao_entra(self):
        criar_usuario("maria")
        resp = self.client.post(reverse("inventario:login"), {"username": "maria", "password": "errada"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.client.get(reverse("inventario:planta")).status_code, 302)

    def test_logout_encerra_a_sessao(self):
        usuario = criar_usuario("maria")
        self.client.force_login(usuario)
        self.client.post(reverse("inventario:logout"))
        self.assertEqual(self.client.get(reverse("inventario:planta")).status_code, 302)

    def test_superusuario_sem_perfil_e_administrador(self):
        from .permissoes import papel_do_usuario
        su = User.objects.create_superuser("root", password=SENHA)
        Perfil.objects.filter(user=su).delete()
        su = User.objects.get(pk=su.pk)
        self.assertEqual(papel_do_usuario(su), Perfil.Papel.ADMIN)


class PerfisTests(BaseTestCase):  # administrador e usuário comum
    def setUp(self):
        super().setUp()
        self.amb = criar_ambiente("Sala TI")
        self.eq = novo_equipamento(self.amb)

    def test_usuario_comum_pode_ver(self):
        self.entrar_como(Perfil.Papel.USUARIO)
        for nome, args in (("planta", []), ("equipamento_lista", []), ("equipamento_detalhe", [self.eq.pk]), ("chamado_lista", [])):
            self.assertEqual(self.client.get(reverse(f"inventario:{nome}", args=args)).status_code, 200, nome)

    def test_usuario_comum_nao_acessa_gestao(self):  # ambientes, categorias e exportação são do técnico e do administrador
        self.entrar_como(Perfil.Papel.USUARIO)
        for nome in ("ambiente_lista", "categoria_lista", "equipamento_csv"):
            self.assertEqual(self.client.get(reverse(f"inventario:{nome}")).status_code, 403, nome)
        menu = self.client.get(reverse("inventario:planta")).content.decode()
        for destino in ('href="/ambientes/"', 'href="/categorias/"', 'href="/usuarios/"'):
            self.assertNotIn(destino, menu)
        self.assertIn("Meus chamados", menu)

    def test_usuario_comum_nao_edita_nem_exclui_nem_administra(self):
        self.entrar_como(Perfil.Papel.USUARIO)
        for nome, args in (
            ("equipamento_novo", []), ("equipamento_editar", [self.eq.pk]), ("equipamento_mover", [self.eq.pk]),
            ("equipamento_inativar", [self.eq.pk]), ("manutencao_nova", [self.eq.pk]), ("ambiente_novo", []),
            ("ambiente_editar", [self.amb.pk]), ("categoria_nova", []), ("equipamento_excluir", [self.eq.pk]),
            ("ambiente_excluir", [self.amb.pk]), ("usuarios", []), ("usuario_novo", []), ("planta_fundo", []),
        ):
            self.assertEqual(self.client.get(reverse(f"inventario:{nome}", args=args)).status_code, 403, nome)

    def test_usuario_comum_nao_cria_equipamento_nem_mexe_na_planta(self):
        self.entrar_como(Perfil.Papel.USUARIO)
        resp = self.client.post(reverse("inventario:equipamento_novo"), dados_equipamento(self.amb, patrimonio="X1"))
        self.assertEqual(resp.status_code, 403)
        self.assertFalse(Equipamento.objects.filter(patrimonio="X1").exists())
        for nome, corpo in (("planta_equipamento_pos", {"x": 10, "y": 10}),
                            ("planta_ambiente_pos", {"x": 1, "y": 1, "largura": 20, "altura": 20})):
            pk = self.eq.pk if nome == "planta_equipamento_pos" else self.amb.pk
            api = self.client.post(reverse(f"inventario:{nome}", args=[pk]), data=json.dumps(corpo), content_type="application/json")
            self.assertEqual(api.status_code, 403, nome)

    def test_usuario_comum_ve_so_o_botao_de_chamado_na_ficha(self):
        self.entrar_como(Perfil.Papel.USUARIO)
        ficha = self.client.get(self.eq.get_absolute_url())
        self.assertContains(ficha, "Abrir chamado")
        for texto in ("Registrar manutenção", "Mover de ambiente", "Inativar", "Excluir", ">Editar<", "Histórico de manutenção"):
            self.assertNotContains(ficha, texto)

    def test_planta_so_libera_edicao_para_admin(self):
        self.assertTrue(self.client.get(reverse("inventario:planta")).context["dados"]["pode_editar"])
        self.entrar_como(Perfil.Papel.USUARIO)
        resp = self.client.get(reverse("inventario:planta"))
        self.assertFalse(resp.context["dados"]["pode_editar"])
        self.assertNotContains(resp, 'id="modo-edicao"')

    def test_admin_ve_a_lista_de_usuarios(self):
        self.assertEqual(self.client.get(reverse("inventario:usuarios")).status_code, 200)

    def test_menu_usuarios_so_aparece_para_admin(self):
        self.assertContains(self.client.get(reverse("inventario:planta")), ">Usuários<")
        self.entrar_como(Perfil.Papel.USUARIO)
        self.assertNotContains(self.client.get(reverse("inventario:planta")), ">Usuários<")

    def test_admin_altera_perfil_de_outro_usuario(self):
        alvo = criar_usuario("joao")
        resp = self.client.post(reverse("inventario:usuario_papel", args=[alvo.pk]), {"papel": Perfil.Papel.ADMIN})
        self.assertRedirects(resp, reverse("inventario:usuarios"))
        alvo.perfil.refresh_from_db()
        self.assertEqual(alvo.perfil.papel, Perfil.Papel.ADMIN)

    def test_admin_nao_remove_o_proprio_acesso(self):
        gerente = criar_usuario("gerente", Perfil.Papel.ADMIN)
        self.client.force_login(gerente)
        self.client.post(reverse("inventario:usuario_papel", args=[gerente.pk]), {"papel": Perfil.Papel.USUARIO})
        gerente.perfil.refresh_from_db()
        self.assertEqual(gerente.perfil.papel, Perfil.Papel.ADMIN)

    def test_perfil_invalido_e_ignorado(self):
        alvo = criar_usuario("joao")
        for invalido in ("chefe", "consulta"):
            self.client.post(reverse("inventario:usuario_papel", args=[alvo.pk]), {"papel": invalido})
        alvo.perfil.refresh_from_db()
        self.assertEqual(alvo.perfil.papel, Perfil.Papel.USUARIO)

    def test_usuario_comum_nao_altera_perfis(self):
        alvo = criar_usuario("joao")
        self.entrar_como(Perfil.Papel.USUARIO)
        resp = self.client.post(reverse("inventario:usuario_papel", args=[alvo.pk]), {"papel": Perfil.Papel.ADMIN})
        self.assertEqual(resp.status_code, 403)

    def test_perfil_antigo_do_banco_vira_usuario_comum(self):
        antigo = criar_usuario("antigo")
        Perfil.objects.filter(user=antigo).update(papel="consulta")  # valor de versões anteriores
        self.client.force_login(User.objects.get(pk=antigo.pk))
        self.assertEqual(self.client.get(reverse("inventario:equipamento_novo")).status_code, 403)
        self.client.force_login(self.admin)
        resp = self.client.get(reverse("inventario:usuarios"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "antigo")


class UsuariosAdminTests(BaseTestCase):  # contas criadas pelo administrador
    def dados(self, **extra):
        base = {"username": "ana", "first_name": "Ana", "email": "ana@exemplo.com", "papel": "usuario",
                "password1": SENHA, "password2": SENHA}
        base.update(extra)
        return base

    def test_admin_cria_usuario_comum(self):
        resp = self.client.post(reverse("inventario:usuario_novo"), self.dados())
        self.assertRedirects(resp, reverse("inventario:usuarios"))
        ana = User.objects.get(username="ana")
        self.assertEqual(ana.perfil.papel, Perfil.Papel.USUARIO)
        self.assertTrue(ana.check_password(SENHA))

    def test_admin_cria_outro_administrador(self):
        self.client.post(reverse("inventario:usuario_novo"), self.dados(username="chefe", papel="admin"))
        self.assertEqual(User.objects.get(username="chefe").perfil.papel, Perfil.Papel.ADMIN)

    def test_senhas_diferentes_nao_criam_usuario(self):
        resp = self.client.post(reverse("inventario:usuario_novo"), self.dados(password2="outra-senha-456"))
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="ana").exists())

    def test_perfil_invalido_nao_cria_usuario(self):
        self.client.post(reverse("inventario:usuario_novo"), self.dados(papel="consulta"))
        self.assertFalse(User.objects.filter(username="ana").exists())

    def test_usuario_criado_consegue_entrar(self):
        self.client.post(reverse("inventario:usuario_novo"), self.dados())
        self.client.logout()
        resp = self.client.post(reverse("inventario:login"), {"username": "ana", "password": SENHA})
        self.assertRedirects(resp, reverse("inventario:planta"))

    def test_desativar_e_reativar_conta(self):
        alvo = criar_usuario("joao")
        url = reverse("inventario:usuario_ativo", args=[alvo.pk])
        self.client.post(url)
        alvo.refresh_from_db()
        self.assertFalse(alvo.is_active)
        self.client.post(url)
        alvo.refresh_from_db()
        self.assertTrue(alvo.is_active)

    def test_conta_desativada_nao_entra(self):
        alvo = criar_usuario("joao")
        self.client.post(reverse("inventario:usuario_ativo", args=[alvo.pk]))
        self.client.logout()
        resp = self.client.post(reverse("inventario:login"), {"username": "joao", "password": SENHA})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.client.get(reverse("inventario:planta")).status_code, 302)

    def test_nao_desativa_a_si_mesmo_nem_superusuario(self):
        self.client.post(reverse("inventario:usuario_ativo", args=[self.admin.pk]))
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        su = User.objects.create_superuser("root", password=SENHA)
        self.client.post(reverse("inventario:usuario_ativo", args=[su.pk]))
        su.refresh_from_db()
        self.assertTrue(su.is_active)

    def test_usuario_comum_nao_ativa_nem_desativa(self):
        alvo = criar_usuario("joao")
        self.entrar_como(Perfil.Papel.USUARIO)
        self.assertEqual(self.client.post(reverse("inventario:usuario_ativo", args=[alvo.pk])).status_code, 403)

    def test_usuario_altera_a_propria_senha(self):
        resp = self.client.post(reverse("inventario:senha"), {
            "old_password": SENHA, "new_password1": "Nova-senha-456!", "new_password2": "Nova-senha-456!",
        })
        self.assertRedirects(resp, reverse("inventario:home"), fetch_redirect_response=False)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password("Nova-senha-456!"))

    def test_senha_atual_errada_nao_altera(self):
        self.client.post(reverse("inventario:senha"), {
            "old_password": "errada", "new_password1": "Nova-senha-456!", "new_password2": "Nova-senha-456!",
        })
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password(SENHA))


class CategoriaPersonalizadaTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.amb = criar_ambiente("Sala TI")

    def criar(self, nome="Projetor", cor="#ff8800"):
        return self.client.post(reverse("inventario:categoria_nova"), {"nome": nome, "cor": cor})

    def test_cria_categoria_personalizada(self):
        resp = self.criar()
        self.assertRedirects(resp, reverse("inventario:categoria_lista"))
        cat = CategoriaPersonalizada.objects.get()
        self.assertEqual((cat.nome, cat.valor, cat.cor), ("Projetor", "projetor", "#ff8800"))

    def test_nome_repetido_ou_igual_a_padrao_e_recusado(self):
        self.criar("Projetor")
        for nome in ("projetor", "PROJETOR", "Computador", "computador", "Impressora / scanner"):
            self.criar(nome)
        self.assertEqual(CategoriaPersonalizada.objects.count(), 1)

    def test_nome_sem_letras_e_recusado(self):
        self.criar("!!!")
        self.assertEqual(CategoriaPersonalizada.objects.count(), 0)

    def test_cor_invalida_e_recusada(self):
        self.criar("Projetor", "vermelho")
        self.assertEqual(CategoriaPersonalizada.objects.count(), 0)

    def test_nova_categoria_vale_no_cadastro_de_equipamento(self):
        self.criar()
        resp = self.client.post(reverse("inventario:equipamento_novo"), dados_equipamento(self.amb, patrimonio="P1", categoria="projetor"))
        self.assertEqual(resp.status_code, 302)
        eq = Equipamento.objects.get(patrimonio="P1")
        self.assertEqual(eq.categoria_nome, "Projetor")
        self.assertContains(self.client.get(eq.get_absolute_url()), "Projetor")

    def test_categoria_inexistente_e_recusada_no_equipamento(self):
        resp = self.client.post(reverse("inventario:equipamento_novo"), dados_equipamento(self.amb, patrimonio="P2", categoria="nao-existe"))
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Equipamento.objects.filter(patrimonio="P2").exists())

    def test_categoria_personalizada_aparece_no_csv_na_busca_e_na_planta(self):
        self.criar("Projetor", "#ff8800")
        novo_equipamento(self.amb, "P3", categoria="projetor")
        csv_texto = self.client.get(reverse("inventario:equipamento_csv")).content.decode("utf-8-sig")
        self.assertIn("Projetor", csv_texto)
        self.assertContains(self.client.get(reverse("inventario:equipamento_lista"), {"categoria": "projetor"}), "P3")
        dados = self.client.get(reverse("inventario:planta")).context["dados"]
        item = [e for e in dados["equipamentos"] if e["patrimonio"] == "P3"][0]
        self.assertEqual((item["categoria_label"], item["categoria_cor"]), ("Projetor", "#ff8800"))
        self.assertIn(["projetor", "Projetor", "#ff8800"], dados["categorias"])

    def test_usuario_comum_nao_cria_categoria(self):
        self.entrar_como(Perfil.Papel.USUARIO)
        self.assertEqual(self.criar().status_code, 403)

    def test_exclusao_bloqueada_se_ha_equipamento_usando(self):
        self.criar()
        cat = CategoriaPersonalizada.objects.get()
        novo_equipamento(self.amb, "P4", categoria="projetor")
        self.client.post(reverse("inventario:categoria_excluir", args=[cat.pk]))
        self.assertTrue(CategoriaPersonalizada.objects.filter(pk=cat.pk).exists())

    def test_admin_exclui_categoria_sem_uso(self):
        self.criar()
        cat = CategoriaPersonalizada.objects.get()
        self.client.post(reverse("inventario:categoria_excluir", args=[cat.pk]))
        self.assertFalse(CategoriaPersonalizada.objects.exists())

    def test_usuario_comum_nao_exclui_categoria(self):
        self.criar()
        cat = CategoriaPersonalizada.objects.get()
        self.entrar_como(Perfil.Papel.USUARIO)
        self.assertEqual(self.client.post(reverse("inventario:categoria_excluir", args=[cat.pk])).status_code, 403)


class ChamadoTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.amb = criar_ambiente("Recepção")
        self.eq = novo_equipamento(self.amb, "CH1")

    def abrir(self, **extra):
        dados = {"descricao": "Não liga", "prioridade": "alta"}
        dados.update(extra)
        return self.client.post(reverse("inventario:chamado_novo", args=[self.eq.pk]), dados)

    def test_usuario_comum_abre_chamado(self):
        consulta = self.entrar_como(Perfil.Papel.USUARIO)
        resp = self.abrir()
        chamado = Chamado.objects.get()
        self.assertRedirects(resp, chamado.get_absolute_url())
        self.assertEqual((chamado.status, chamado.aberto_por, chamado.prioridade), (Chamado.Status.ABERTO, consulta, "alta"))

    def test_abrir_chamado_nao_muda_o_status_do_equipamento(self):
        self.abrir()
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.status, Equipamento.Status.EM_USO)

    def test_descricao_obrigatoria(self):
        self.abrir(descricao="   ")
        self.assertEqual(Chamado.objects.count(), 0)

    def test_iniciar_atendimento_coloca_equipamento_em_manutencao(self):
        self.abrir()
        chamado = Chamado.objects.get()
        self.client.post(reverse("inventario:chamado_iniciar", args=[chamado.pk]))
        chamado.refresh_from_db(); self.eq.refresh_from_db()
        self.assertEqual(chamado.status, Chamado.Status.EM_ATENDIMENTO)
        self.assertEqual(chamado.responsavel, self.admin)
        self.assertEqual(self.eq.status, Equipamento.Status.MANUTENCAO)
        self.assertEqual(chamado.status_equipamento_anterior, "em_uso")

    def test_usuario_comum_nao_inicia_nem_conclui(self):
        self.abrir()
        chamado = Chamado.objects.get()
        self.entrar_como(Perfil.Papel.USUARIO)
        self.assertEqual(self.client.post(reverse("inventario:chamado_iniciar", args=[chamado.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("inventario:chamado_concluir", args=[chamado.pk]), {"resolucao": "x"}).status_code, 403)

    def test_concluir_registra_manutencao_e_devolve_o_status(self):
        self.eq.status = Equipamento.Status.ESTOQUE
        self.eq.save()
        self.abrir()
        chamado = Chamado.objects.get()
        self.client.post(reverse("inventario:chamado_iniciar", args=[chamado.pk]))
        self.client.post(reverse("inventario:chamado_concluir", args=[chamado.pk]), {"resolucao": "Troca da fonte"})
        chamado.refresh_from_db(); self.eq.refresh_from_db()
        self.assertEqual(chamado.status, Chamado.Status.CONCLUIDO)
        self.assertIsNotNone(chamado.concluido_em)
        self.assertEqual(self.eq.status, Equipamento.Status.ESTOQUE)  # voltou ao que era
        m = Manutencao.objects.get()
        self.assertEqual((m.equipamento, m.problema, m.acao, m.usuario), (self.eq, "Não liga", "Troca da fonte", self.admin))

    def test_concluir_exige_resolucao(self):
        self.abrir()
        chamado = Chamado.objects.get()
        self.client.post(reverse("inventario:chamado_concluir", args=[chamado.pk]), {"resolucao": "  "})
        chamado.refresh_from_db()
        self.assertEqual(chamado.status, Chamado.Status.ABERTO)
        self.assertEqual(Manutencao.objects.count(), 0)

    def test_cancelar_em_atendimento_devolve_o_status(self):
        self.abrir()
        chamado = Chamado.objects.get()
        self.client.post(reverse("inventario:chamado_iniciar", args=[chamado.pk]))
        self.client.post(reverse("inventario:chamado_cancelar", args=[chamado.pk]))
        chamado.refresh_from_db(); self.eq.refresh_from_db()
        self.assertEqual(chamado.status, Chamado.Status.CANCELADO)
        self.assertEqual(self.eq.status, Equipamento.Status.EM_USO)

    def test_cancelar_chamado_aberto_nao_mexe_no_equipamento(self):
        self.abrir()
        chamado = Chamado.objects.get()
        self.client.post(reverse("inventario:chamado_cancelar", args=[chamado.pk]))
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.status, Equipamento.Status.EM_USO)

    def test_nao_inicia_duas_vezes_nem_mexe_em_chamado_encerrado(self):
        self.abrir()
        chamado = Chamado.objects.get()
        url_iniciar = reverse("inventario:chamado_iniciar", args=[chamado.pk])
        self.client.post(url_iniciar)
        self.client.post(url_iniciar)
        self.client.post(reverse("inventario:chamado_concluir", args=[chamado.pk]), {"resolucao": "ok"})
        self.client.post(reverse("inventario:chamado_cancelar", args=[chamado.pk]))
        chamado.refresh_from_db()
        self.assertEqual(chamado.status, Chamado.Status.CONCLUIDO)
        self.assertEqual(Manutencao.objects.count(), 1)

    def test_com_dois_chamados_o_equipamento_so_sai_da_manutencao_no_ultimo(self):
        self.abrir()
        self.abrir(descricao="Barulho")
        c1, c2 = Chamado.objects.order_by("id")
        for c in (c1, c2):
            self.client.post(reverse("inventario:chamado_iniciar", args=[c.pk]))
        self.client.post(reverse("inventario:chamado_concluir", args=[c1.pk]), {"resolucao": "a"})
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.status, Equipamento.Status.MANUTENCAO)
        self.client.post(reverse("inventario:chamado_concluir", args=[c2.pk]), {"resolucao": "b"})
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.status, Equipamento.Status.EM_USO)

    def test_equipamento_ja_em_manutencao_continua_assim_apos_o_chamado(self):
        self.eq.status = Equipamento.Status.MANUTENCAO
        self.eq.save()
        self.abrir()
        chamado = Chamado.objects.get()
        self.client.post(reverse("inventario:chamado_iniciar", args=[chamado.pk]))
        self.client.post(reverse("inventario:chamado_concluir", args=[chamado.pk]), {"resolucao": "ok"})
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.status, Equipamento.Status.MANUTENCAO)

    def test_lista_filtra_por_situacao(self):
        self.abrir()
        self.abrir(descricao="Outro problema")
        c2 = Chamado.objects.order_by("id").last()
        self.client.post(reverse("inventario:chamado_cancelar", args=[c2.pk]))
        url = reverse("inventario:chamado_lista")
        self.assertEqual(len(self.client.get(url, {"status": "ativos"}).context["chamados"]), 1)
        self.assertEqual(len(self.client.get(url, {"status": "cancelado"}).context["chamados"]), 1)
        self.assertEqual(len(self.client.get(url).context["chamados"]), 2)

    def test_ficha_e_planta_mostram_chamados(self):
        self.abrir()
        self.assertContains(self.client.get(self.eq.get_absolute_url()), "Não liga")
        dados = self.client.get(reverse("inventario:planta")).context["dados"]
        self.assertEqual(dados["equipamentos"][0]["chamados_abertos"], 1)


class MovimentacaoComStatusTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.origem = criar_ambiente("Recepção")
        self.destino = criar_ambiente("Oficina")
        self.eq = novo_equipamento(self.origem, "MV1")
        self.url = reverse("inventario:equipamento_mover", args=[self.eq.pk])

    def test_mover_pode_trocar_o_status_para_manutencao(self):
        self.client.post(self.url, {"destino": self.destino.pk, "status": "manutencao", "observacao": "Enviado para reparo"})
        self.eq.refresh_from_db()
        self.assertEqual((self.eq.ambiente, self.eq.status), (self.destino, Equipamento.Status.MANUTENCAO))
        mov = self.eq.movimentacoes.get()
        self.assertEqual((mov.status_anterior, mov.status_novo, mov.usuario), ("em_uso", "manutencao", self.admin))
        self.assertTrue(mov.mudou_status)

    def test_historico_mostra_a_troca_de_status(self):
        self.client.post(self.url, {"destino": self.destino.pk, "status": "manutencao"})
        ficha = self.client.get(self.eq.get_absolute_url())
        self.assertContains(ficha, "Em uso")
        self.assertContains(ficha, "Em manutenção")

    def test_sem_status_o_equipamento_mantem_o_atual(self):
        self.client.post(self.url, {"destino": self.destino.pk, "status": ""})
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.status, Equipamento.Status.EM_USO)
        self.assertFalse(self.eq.movimentacoes.get().mudou_status)

    def test_nao_permite_inativar_pela_movimentacao(self):
        resp = self.client.post(self.url, {"destino": self.destino.pk, "status": "inativo"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.eq.movimentacoes.count(), 0)

    def test_historico_registra_quem_moveu(self):
        self.client.post(self.url, {"destino": self.destino.pk})
        self.assertContains(self.client.get(self.eq.get_absolute_url()), "admin_teste")


class ExclusaoTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.amb = criar_ambiente("Sala TI")
        self.eq = novo_equipamento(self.amb, "EX1")

    def test_pagina_de_confirmacao_avisa_sobre_o_historico(self):
        resp = self.client.get(reverse("inventario:equipamento_excluir", args=[self.eq.pk]))
        self.assertContains(resp, "Confirmar exclusão")
        self.assertContains(resp, "histórico")
        self.assertTrue(Equipamento.objects.filter(pk=self.eq.pk).exists())

    def test_admin_exclui_equipamento_e_historicos(self):
        Manutencao.objects.create(equipamento=self.eq, data="2026-01-01", problema="a", acao="b")
        self.client.post(reverse("inventario:equipamento_excluir", args=[self.eq.pk]))
        self.assertFalse(Equipamento.objects.filter(pk=self.eq.pk).exists())
        self.assertEqual(Manutencao.objects.count(), 0)

    def test_botao_excluir_so_para_admin(self):
        self.assertContains(self.client.get(self.eq.get_absolute_url()), "Excluir")
        self.entrar_como(Perfil.Papel.USUARIO)
        self.assertNotContains(self.client.get(self.eq.get_absolute_url()), "Excluir")

    def test_usuario_comum_nao_exclui_equipamento(self):
        self.entrar_como(Perfil.Papel.USUARIO)
        self.assertEqual(self.client.post(reverse("inventario:equipamento_excluir", args=[self.eq.pk])).status_code, 403)
        self.assertTrue(Equipamento.objects.filter(pk=self.eq.pk).exists())

    def test_ambiente_com_equipamento_nao_pode_ser_excluido(self):
        self.client.post(reverse("inventario:ambiente_excluir", args=[self.amb.pk]))
        self.assertTrue(Ambiente.objects.filter(pk=self.amb.pk).exists())

    def test_ambiente_vazio_e_sem_historico_pode_ser_excluido(self):
        vazio = criar_ambiente("Almoxarifado")
        self.client.post(reverse("inventario:ambiente_excluir", args=[vazio.pk]))
        self.assertFalse(Ambiente.objects.filter(pk=vazio.pk).exists())

    def test_ambiente_no_historico_de_movimentacao_e_protegido(self):
        destino = criar_ambiente("Oficina")
        self.eq.mover_para(destino)
        self.eq.mover_para(self.amb)
        self.client.post(reverse("inventario:ambiente_excluir", args=[destino.pk]))
        self.assertTrue(Ambiente.objects.filter(pk=destino.pk).exists())

    def test_get_de_exclusao_nao_apaga_nada(self):
        self.client.get(reverse("inventario:equipamento_excluir", args=[self.eq.pk]))
        self.assertTrue(Equipamento.objects.filter(pk=self.eq.pk).exists())


class CategoriaOutroTests(BaseTestCase):  # escolher "Outro" abre a caixa "Qual categoria?"
    def setUp(self):
        super().setUp()
        self.amb = criar_ambiente("Sala TI")

    def cadastrar(self, patrimonio, categoria="outro", outro=""):
        return self.client.post(
            reverse("inventario:equipamento_novo"),
            dados_equipamento(self.amb, patrimonio=patrimonio, categoria=categoria, categoria_outro=outro),
        )

    def test_formulario_tem_a_caixa_qual_categoria(self):
        resp = self.client.get(reverse("inventario:equipamento_novo"))
        self.assertContains(resp, 'id="id_categoria_outro"')
        self.assertContains(resp, "Qual categoria?")

    def test_outro_com_nome_cria_categoria_nova_e_usa_no_equipamento(self):
        self.assertEqual(self.cadastrar("O1", outro="Projetor").status_code, 302)
        cat = CategoriaPersonalizada.objects.get()
        self.assertEqual((cat.nome, cat.valor), ("Projetor", "projetor"))
        self.assertRegex(cat.cor, r"^#[0-9a-f]{6}$")
        eq = Equipamento.objects.get(patrimonio="O1")
        self.assertEqual((eq.categoria, eq.categoria_nome), ("projetor", "Projetor"))

    def test_nome_ja_existente_reaproveita_a_categoria(self):
        self.cadastrar("O1", outro="Projetor")
        self.cadastrar("O2", outro="  projetor ")
        self.assertEqual(CategoriaPersonalizada.objects.count(), 1)
        self.assertEqual(Equipamento.objects.get(patrimonio="O2").categoria, "projetor")

    def test_outro_sem_nome_continua_outro(self):
        self.cadastrar("O3", outro="")
        self.assertEqual(Equipamento.objects.get(patrimonio="O3").categoria, "outro")
        self.assertEqual(CategoriaPersonalizada.objects.count(), 0)

    def test_nome_de_categoria_padrao_usa_a_padrao(self):
        self.cadastrar("O4", outro="Monitor")
        self.assertEqual(Equipamento.objects.get(patrimonio="O4").categoria, "monitor")
        self.assertEqual(CategoriaPersonalizada.objects.count(), 0)

    def test_nome_invalido_e_recusado_e_nao_cria_nada(self):
        resp = self.cadastrar("O5", outro="!!!")
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Equipamento.objects.filter(patrimonio="O5").exists())
        self.assertEqual(CategoriaPersonalizada.objects.count(), 0)

    def test_caixa_e_ignorada_quando_a_categoria_nao_e_outro(self):
        self.cadastrar("O6", categoria="monitor", outro="Projetor")
        self.assertEqual(Equipamento.objects.get(patrimonio="O6").categoria, "monitor")
        self.assertEqual(CategoriaPersonalizada.objects.count(), 0)

    def test_erro_em_outro_campo_nao_cria_a_categoria(self):
        resp = self.client.post(
            reverse("inventario:equipamento_novo"),
            dados_equipamento(self.amb, patrimonio="O7", categoria="outro", categoria_outro="Projetor", modelo=""),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(CategoriaPersonalizada.objects.count(), 0)

    def test_cores_automaticas_variam(self):
        self.cadastrar("O8", outro="Projetor")
        self.cadastrar("O9", outro="Telefone")
        cores = list(CategoriaPersonalizada.objects.order_by("id").values_list("cor", flat=True))
        self.assertEqual(len(set(cores)), 2)


class HistoricoDeStatusTests(BaseTestCase):  # manutenção e outras trocas de status aparecem na movimentação
    def setUp(self):
        super().setUp()
        self.amb = criar_ambiente("Recepção")
        self.eq = novo_equipamento(self.amb, "HS1")

    def chamado_em_atendimento(self):
        chamado = Chamado.objects.create(equipamento=self.eq, descricao="Não liga", aberto_por=self.admin)
        self.client.post(reverse("inventario:chamado_iniciar", args=[chamado.pk]))
        return chamado

    def test_iniciar_chamado_registra_entrada_em_manutencao(self):
        chamado = self.chamado_em_atendimento()
        mov = self.eq.movimentacoes.get()
        self.assertEqual((mov.status_anterior, mov.status_novo), ("em_uso", "manutencao"))
        self.assertEqual(mov.origem, mov.destino)
        self.assertEqual(mov.tipo_evento, "Mudança de status")
        self.assertIn(f"Chamado #{chamado.pk}", mov.observacao)
        self.assertEqual(mov.usuario, self.admin)

    def test_concluir_registra_a_saida_da_manutencao(self):
        chamado = self.chamado_em_atendimento()
        self.client.post(reverse("inventario:chamado_concluir", args=[chamado.pk]), {"resolucao": "Troca da fonte"})
        movs = list(self.eq.movimentacoes.order_by("id"))
        self.assertEqual(len(movs), 2)
        self.assertEqual((movs[1].status_anterior, movs[1].status_novo), ("manutencao", "em_uso"))

    def test_cancelar_registra_a_saida_da_manutencao(self):
        chamado = self.chamado_em_atendimento()
        self.client.post(reverse("inventario:chamado_cancelar", args=[chamado.pk]))
        self.assertEqual(self.eq.movimentacoes.count(), 2)

    def test_ficha_mostra_a_manutencao_no_historico_de_movimentacao(self):
        self.chamado_em_atendimento()
        ficha = self.client.get(self.eq.get_absolute_url())
        self.assertContains(ficha, "Mudança de status")
        self.assertContains(ficha, "mesmo ambiente")
        self.assertContains(ficha, "Em manutenção")

    def test_editar_o_status_registra_no_historico(self):
        dados = dados_equipamento(self.amb, patrimonio="HS1", status="manutencao")
        self.client.post(reverse("inventario:equipamento_editar", args=[self.eq.pk]), dados)
        mov = self.eq.movimentacoes.get()
        self.assertEqual((mov.status_anterior, mov.status_novo, mov.tipo_evento), ("em_uso", "manutencao", "Mudança de status"))

    def test_editar_sem_mudar_status_nem_ambiente_nao_registra(self):
        dados = dados_equipamento(self.amb, patrimonio="HS1", nome="Outro nome")
        self.client.post(reverse("inventario:equipamento_editar", args=[self.eq.pk]), dados)
        self.assertEqual(self.eq.movimentacoes.count(), 0)

    def test_inativar_registra_no_historico(self):
        self.client.post(reverse("inventario:equipamento_inativar", args=[self.eq.pk]))
        mov = self.eq.movimentacoes.get()
        self.assertEqual((mov.status_anterior, mov.status_novo), ("em_uso", "inativo"))

    def test_mudar_status_para_o_mesmo_valor_nao_registra(self):
        self.assertIsNone(self.eq.mudar_status("em_uso"))
        self.assertEqual(self.eq.movimentacoes.count(), 0)

    def test_mover_com_status_e_mover_so_ambiente_tem_eventos_diferentes(self):
        destino = criar_ambiente("Oficina")
        self.client.post(reverse("inventario:equipamento_mover", args=[self.eq.pk]), {"destino": destino.pk, "status": "manutencao"})
        self.assertEqual(self.eq.movimentacoes.get().tipo_evento, "Ambiente e status")

    def test_equipamento_ja_em_manutencao_nao_gera_registro_duplicado_ao_iniciar_chamado(self):
        self.eq.status = Equipamento.Status.MANUTENCAO
        self.eq.save()
        self.chamado_em_atendimento()
        self.assertEqual(self.eq.movimentacoes.count(), 0)


class PlantaFundoTests(BaseTestCase):  # imagem real da planta como fundo
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.mkdtemp()
        contexto = override_settings(MEDIA_ROOT=self.tmp)
        contexto.enable()
        self.addCleanup(contexto.disable)
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.url = reverse("inventario:planta_fundo")

    def png(self, nome="planta.png", extra=b""):
        return SimpleUploadedFile(nome, b"\x89PNG\r\n\x1a\n" + b"0" * 64 + extra, content_type="image/png")

    def test_admin_envia_a_imagem_e_a_planta_usa_como_fundo(self):
        resp = self.client.post(self.url, {"imagem": self.png()})
        self.assertRedirects(resp, reverse("inventario:planta"))
        self.assertEqual(PlantaFundo.objects.count(), 1)
        fundo = self.client.get(reverse("inventario:planta")).context["dados"]["fundo"]
        self.assertTrue(fundo["url"].startswith(reverse("inventario:planta_fundo_imagem")))

    def test_planta_sem_imagem_nao_tem_fundo(self):
        self.assertIsNone(self.client.get(reverse("inventario:planta")).context["dados"]["fundo"])

    def test_imagem_e_entregue_para_usuarios_logados(self):
        self.client.post(self.url, {"imagem": self.png()})
        self.entrar_como(Perfil.Papel.USUARIO)
        resp = self.client.get(reverse("inventario:planta_fundo_imagem"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "image/png")
        self.assertTrue(b"".join(resp.streaming_content).startswith(b"\x89PNG"))

    def test_imagem_nao_e_publica(self):
        self.client.post(self.url, {"imagem": self.png()})
        self.client.logout()
        resp = self.client.get(reverse("inventario:planta_fundo_imagem"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login/", resp["Location"])

    def test_sem_imagem_a_rota_devolve_404(self):
        self.assertEqual(self.client.get(reverse("inventario:planta_fundo_imagem")).status_code, 404)

    def test_so_admin_envia_e_remove(self):
        self.entrar_como(Perfil.Papel.USUARIO)
        self.assertEqual(self.client.post(self.url, {"imagem": self.png()}).status_code, 403)
        self.assertEqual(self.client.post(reverse("inventario:planta_fundo_remover")).status_code, 403)
        self.assertEqual(PlantaFundo.objects.count(), 0)

    def test_recusa_extensoes_nao_permitidas(self):
        for nome in ("planta.gif", "planta.svg", "planta.pdf", "planta.exe"):
            arquivo = SimpleUploadedFile(nome, b"\x89PNG\r\n\x1a\n" + b"0" * 64)
            self.assertEqual(self.client.post(self.url, {"imagem": arquivo}).status_code, 200, nome)
        self.assertEqual(PlantaFundo.objects.count(), 0)

    def test_recusa_arquivo_que_nao_e_imagem_mesmo_com_extensao_png(self):
        falso = SimpleUploadedFile("planta.png", b"<script>alert(1)</script>" * 4)
        self.assertEqual(self.client.post(self.url, {"imagem": falso}).status_code, 200)
        self.assertEqual(PlantaFundo.objects.count(), 0)

    def test_recusa_imagem_maior_que_8mb(self):
        grande = SimpleUploadedFile("planta.png", b"\x89PNG\r\n\x1a\n" + b"0" * (8 * 1024 * 1024))
        self.assertEqual(self.client.post(self.url, {"imagem": grande}).status_code, 200)
        self.assertEqual(PlantaFundo.objects.count(), 0)

    def test_aceita_jpg_e_webp(self):
        jpg = SimpleUploadedFile("p.jpg", b"\xff\xd8\xff\xe0" + b"0" * 64)
        self.assertEqual(self.client.post(self.url, {"imagem": jpg}).status_code, 302)
        webp = SimpleUploadedFile("p.webp", b"RIFF\x00\x00\x00\x00WEBP" + b"0" * 64)
        self.assertEqual(self.client.post(self.url, {"imagem": webp}).status_code, 302)

    def test_nova_imagem_substitui_e_apaga_a_antiga(self):
        self.client.post(self.url, {"imagem": self.png("a.png")})
        antiga = PlantaFundo.objects.get().imagem.path
        self.assertTrue(os.path.exists(antiga))
        self.client.post(self.url, {"imagem": self.png("b.png")})
        self.assertEqual(PlantaFundo.objects.count(), 1)
        self.assertFalse(os.path.exists(antiga))

    def test_admin_remove_a_imagem(self):
        self.client.post(self.url, {"imagem": self.png()})
        caminho = PlantaFundo.objects.get().imagem.path
        self.client.post(reverse("inventario:planta_fundo_remover"))
        self.assertEqual(PlantaFundo.objects.count(), 0)
        self.assertFalse(os.path.exists(caminho))
        self.assertIsNone(self.client.get(reverse("inventario:planta")).context["dados"]["fundo"])

    def test_pagina_de_envio_mostra_a_previa(self):
        self.client.post(self.url, {"imagem": self.png()})
        self.assertContains(self.client.get(self.url), "Remover imagem")


class TecnicoTests(BaseTestCase):  # técnico: cadastra, edita e atende, mas não exclui nem administra
    def setUp(self):
        super().setUp()
        self.amb = criar_ambiente("Sala TI")
        self.eq = novo_equipamento(self.amb, "TC1")
        Manutencao.objects.create(equipamento=self.eq, data="2026-01-10", problema="Tela quebrada",
                                  acao="Troca do display XPTO", usuario=self.admin)
        self.tecnico = self.entrar_como(Perfil.Papel.TECNICO)

    def test_tecnico_cadastra_e_edita_equipamento(self):
        resp = self.client.post(reverse("inventario:equipamento_novo"), dados_equipamento(self.amb, patrimonio="TC2"))
        self.assertEqual(resp.status_code, 302)
        dados = dados_equipamento(self.amb, patrimonio="TC1", nome="Editado pelo técnico")
        self.client.post(reverse("inventario:equipamento_editar", args=[self.eq.pk]), dados)
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.nome, "Editado pelo técnico")

    def test_tecnico_move_inativa_e_registra_manutencao(self):
        destino = criar_ambiente("Oficina")
        self.client.post(reverse("inventario:equipamento_mover", args=[self.eq.pk]), {"destino": destino.pk, "status": "manutencao"})
        self.eq.refresh_from_db()
        self.assertEqual((self.eq.ambiente, self.eq.status), (destino, Equipamento.Status.MANUTENCAO))
        url = reverse("inventario:manutencao_nova", args=[self.eq.pk])
        from django.utils import timezone
        resp = self.client.post(url, {"data": timezone.localdate().isoformat(), "problema": "Ruído", "acao": "Limpeza"})
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(self.eq.manutencoes.count(), 2)
        self.client.post(reverse("inventario:equipamento_inativar", args=[self.eq.pk]))
        self.eq.refresh_from_db()
        self.assertTrue(self.eq.esta_inativo)

    def test_tecnico_nao_exclui_nem_administra(self):
        cat = CategoriaPersonalizada.objects.create(nome="Projetor")
        for nome, args in (("ambiente_excluir", [self.amb.pk]),
                           ("categoria_excluir", [cat.pk]), ("usuarios", []), ("usuario_novo", []), ("planta_fundo", [])):
            self.assertEqual(self.client.get(reverse(f"inventario:{nome}", args=args)).status_code, 403, nome)
        self.assertTrue(Equipamento.objects.filter(pk=self.eq.pk).exists())

    def test_tecnico_exclui_equipamento(self):
        resp = self.client.post(reverse("inventario:equipamento_excluir", args=[self.eq.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(Equipamento.objects.filter(pk=self.eq.pk).exists())

    def test_tecnico_cria_categoria_e_usa_o_campo_outro(self):
        self.client.post(reverse("inventario:categoria_nova"), {"nome": "Projetor", "cor": "#ff8800"})
        self.assertTrue(CategoriaPersonalizada.objects.filter(valor="projetor").exists())
        self.client.post(reverse("inventario:equipamento_novo"),
                         dados_equipamento(self.amb, patrimonio="TC3", categoria="outro", categoria_outro="Telefone IP"))
        self.assertEqual(Equipamento.objects.get(patrimonio="TC3").categoria_nome, "Telefone IP")

    def test_tecnico_atende_chamado(self):
        chamado = Chamado.objects.create(equipamento=self.eq, descricao="Não liga", aberto_por=self.admin)
        self.client.post(reverse("inventario:chamado_iniciar", args=[chamado.pk]))
        self.client.post(reverse("inventario:chamado_concluir", args=[chamado.pk]), {"resolucao": "Troca da fonte"})
        chamado.refresh_from_db()
        self.assertEqual((chamado.status, chamado.responsavel), (Chamado.Status.CONCLUIDO, self.tecnico))

    def test_tecnico_nao_cria_nem_edita_ambientes(self):
        for nome, args in (("ambiente_lista", []), ("ambiente_novo", []), ("ambiente_editar", [self.amb.pk])):
            self.assertEqual(self.client.get(reverse(f"inventario:{nome}", args=args)).status_code, 403, nome)
        antes = Ambiente.objects.count()
        self.assertEqual(self.client.post(reverse("inventario:ambiente_novo"), {"nome": "X", "tipo": "setor", "descricao": ""}).status_code, 403)
        self.assertEqual(Ambiente.objects.count(), antes)
        api = self.client.post(reverse("inventario:planta_ambiente_pos", args=[self.amb.pk]),
                               data=json.dumps({"x": 1, "y": 1, "largura": 20, "altura": 20}), content_type="application/json")
        self.assertEqual(api.status_code, 403)
        planta = self.client.get(reverse("inventario:planta"))
        self.assertFalse(planta.context["dados"]["pode_editar_ambientes"])
        self.assertNotContains(planta, "+ Ambiente")
        self.assertNotContains(planta, "Imagem de fundo")
        self.assertNotContains(planta, 'href="/ambientes/"')

    def test_tecnico_mexe_na_planta(self):
        api = self.client.post(
            reverse("inventario:planta_equipamento_pos", args=[self.eq.pk]),
            data=json.dumps({"x": 30, "y": 40}), content_type="application/json",
        )
        self.assertEqual(api.status_code, 200)
        self.assertTrue(self.client.get(reverse("inventario:planta")).context["dados"]["pode_editar"])

    def test_tecnico_ve_o_historico_de_manutencao_e_a_acao_executada(self):
        ficha = self.client.get(self.eq.get_absolute_url())
        self.assertContains(ficha, "Histórico de manutenção")
        self.assertContains(ficha, "Troca do display XPTO")
        self.assertContains(ficha, "Ação executada")

    def test_menu_do_tecnico_nao_tem_usuarios_e_a_ficha_tem_excluir(self):
        planta = self.client.get(reverse("inventario:planta"))
        self.assertNotContains(planta, ">Usuários<")
        self.assertContains(planta, "Técnico")
        self.assertContains(self.client.get(self.eq.get_absolute_url()), "Excluir")

    def test_admin_pode_criar_e_promover_tecnico(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("inventario:usuario_novo"), {
            "username": "tec", "first_name": "Téc", "papel": "tecnico", "password1": SENHA, "password2": SENHA,
        })
        self.assertEqual(User.objects.get(username="tec").perfil.papel, Perfil.Papel.TECNICO)
        alvo = criar_usuario("joao")
        self.client.post(reverse("inventario:usuario_papel", args=[alvo.pk]), {"papel": "tecnico"})
        alvo.perfil.refresh_from_db()
        self.assertEqual(alvo.perfil.papel, Perfil.Papel.TECNICO)


class SigiloDaManutencaoTests(BaseTestCase):  # usuário comum não vê o histórico de manutenção nem a ação executada
    ACAO = "Troca do display XPTO"
    RESOLUCAO = "Resolvido com troca da placa YYY"

    def setUp(self):
        super().setUp()
        self.amb = criar_ambiente("Sala TI")
        self.eq = novo_equipamento(self.amb, "SG1")
        Manutencao.objects.create(equipamento=self.eq, data="2026-01-10", problema="Tela quebrada", acao=self.ACAO)
        self.chamado = Chamado.objects.create(
            equipamento=self.eq, descricao="Equipamento não liga", status=Chamado.Status.CONCLUIDO,
            resolucao=self.RESOLUCAO, aberto_por=self.admin,
        )

    def test_usuario_comum_nao_ve_o_historico_de_manutencao_na_ficha(self):
        self.entrar_como(Perfil.Papel.USUARIO)
        resp = self.client.get(self.eq.get_absolute_url())
        self.assertEqual(list(resp.context["manutencoes"]), [])
        for texto in ("Histórico de manutenção", self.ACAO, "Ação executada", "Tela quebrada"):
            self.assertNotContains(resp, texto)

    def test_usuario_comum_ve_o_proprio_chamado_mas_nao_a_resolucao(self):
        comum = self.entrar_como(Perfil.Papel.USUARIO)
        Chamado.objects.filter(pk=self.chamado.pk).update(aberto_por=comum)
        resp = self.client.get(self.chamado.get_absolute_url())
        self.assertContains(resp, "Equipamento não liga")
        self.assertContains(resp, "Concluído")
        self.assertNotContains(resp, self.RESOLUCAO)
        self.assertNotContains(resp, "Resolução")

    def test_tecnico_e_admin_veem_manutencao_e_resolucao(self):
        for papel in (Perfil.Papel.TECNICO, Perfil.Papel.ADMIN):
            self.entrar_como(papel)
            ficha = self.client.get(self.eq.get_absolute_url())
            self.assertContains(ficha, self.ACAO)
            self.assertContains(self.client.get(self.chamado.get_absolute_url()), self.RESOLUCAO)

    def test_usuario_comum_nao_ve_historico_de_movimentacao_nem_chamados_de_outros(self):
        comum = self.entrar_como(Perfil.Papel.USUARIO)
        ficha = self.client.get(self.eq.get_absolute_url())
        self.assertNotContains(ficha, "Histórico de movimentação")
        self.assertNotContains(ficha, "Equipamento não liga")  # chamado aberto por outra pessoa
        self.assertEqual(self.client.get(self.chamado.get_absolute_url()).status_code, 404)
        lista = self.client.get(reverse("inventario:chamado_lista"))
        self.assertNotContains(lista, "Equipamento não liga")
        meu = Chamado.objects.create(equipamento=self.eq, descricao="Meu problema", aberto_por=comum)
        self.assertContains(self.client.get(reverse("inventario:chamado_lista")), "Meu problema")
        self.assertContains(self.client.get(self.eq.get_absolute_url()), "Meu problema")
        self.assertEqual(self.client.get(meu.get_absolute_url()).status_code, 200)

    def test_a_acao_executada_nao_aparece_em_nenhuma_outra_tela_do_usuario_comum(self):
        self.entrar_como(Perfil.Papel.USUARIO)
        for nome in ("chamado_lista", "equipamento_lista", "planta", "equipamento_csv", "ambiente_lista", "categoria_lista"):
            resp = self.client.get(reverse(f"inventario:{nome}"))
            conteudo = resp.content.decode("utf-8", errors="ignore")
            self.assertNotIn(self.ACAO, conteudo, nome)
            self.assertNotIn(self.RESOLUCAO, conteudo, nome)

    def test_usuario_comum_nao_registra_manutencao(self):
        self.entrar_como(Perfil.Papel.USUARIO)
        self.assertEqual(self.client.get(reverse("inventario:manutencao_nova", args=[self.eq.pk])).status_code, 403)

    def test_concluir_chamado_continua_registrando_a_manutencao_para_quem_pode_ver(self):
        chamado = Chamado.objects.create(equipamento=self.eq, descricao="Barulho", aberto_por=self.admin)
        self.client.post(reverse("inventario:chamado_iniciar", args=[chamado.pk]))
        self.client.post(reverse("inventario:chamado_concluir", args=[chamado.pk]), {"resolucao": "Limpeza dos coolers"})
        self.assertContains(self.client.get(self.eq.get_absolute_url()), "Limpeza dos coolers")
        self.entrar_como(Perfil.Papel.USUARIO)
        self.assertNotContains(self.client.get(self.eq.get_absolute_url()), "Limpeza dos coolers")


class PlantaChamadosTests(BaseTestCase):
    def test_planta_conta_chamados_ativos_por_ambiente(self):
        amb = criar_ambiente("Sala X")
        eq = novo_equipamento(amb, patrimonio="CH01")
        Chamado.objects.create(equipamento=eq, descricao="x", prioridade="alta")
        ctx = self.client.get(reverse("inventario:planta")).context
        self.assertEqual(ctx["resumo"]["chamados"], 1)
        self.assertEqual([a["chamados"] for a in ctx["dados"]["ambientes"] if a["id"] == amb.pk], [1])


class SeedCartorioDemoTests(TestCase):
    def test_carrega_planta_de_exemplo_e_e_idempotente(self):
        from django.core.management import call_command
        call_command("seed_cartorio_demo", stdout=StringIO())
        call_command("seed_cartorio_demo", stdout=StringIO())
        self.assertEqual(Ambiente.objects.count(), 15)
        self.assertEqual(Equipamento.objects.count(), 27)  # as 3 impressoras da mesa do Firmas foram acrescentadas
        self.assertEqual(Chamado.objects.count(), 3)
        self.assertEqual(Equipamento.objects.get(patrimonio="DEMO-104").status, "manutencao")

    def test_icones_de_exemplo_nao_se_sobrepoem_e_ficam_dentro_da_planta(self):
        from inventario.dados_exemplo import EQUIPAMENTOS, PLANTA_LARGURA, PLANTA_ALTURA
        pontos = [(e[0], e[6], e[7]) for e in EQUIPAMENTOS]
        for pat, x, y in pontos:
            self.assertTrue(0 < x < PLANTA_LARGURA and 0 < y < PLANTA_ALTURA, pat)
        for i, (p1, x1, y1) in enumerate(pontos):
            for p2, x2, y2 in pontos[i + 1:]:
                self.assertGreaterEqual(((x1 - x2) ** 2 + (y1 - y2) ** 2) ** .5, 15, f"{p1} e {p2} se sobrepõem na planta")

    def test_pagina_da_planta_tem_a_chave_para_esconder_os_icones(self):
        from django.contrib.auth.models import User
        User.objects.create_superuser("chefe", "c@c.com", "senha12345")
        self.client.login(username="chefe", password="senha12345")
        html = self.client.get(reverse("inventario:planta")).content.decode()
        self.assertIn('id="icones" checked', html)  # ligada por padrão
        self.assertIn('id="rotulos"', html)

    def test_planta_vetorial_tem_o_que_o_cartorio_tem(self):
        from pathlib import Path
        svg = (Path(__file__).parent / "static/inventario/demo/planta_cartorio.svg").read_text(encoding="utf-8")
        for marca in ('id="paredes"', 'id="guiches"', 'id="mobilia"', 'id="portas"'):
            self.assertIn(marca, svg)
        self.assertEqual(svg.count("<line") >= 20, True)


class EstoqueEFiltroTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.ti = Ambiente.objects.create(nome="Sala de TI", tipo="sala", e_estoque=True)
        self.sala = criar_ambiente("Sala X")
        self.eq = novo_equipamento(self.sala, patrimonio="ES01")

    def test_so_um_ambiente_de_estoque(self):
        outro = Ambiente.objects.create(nome="Outra", tipo="sala", e_estoque=True)
        self.ti.refresh_from_db()
        self.assertFalse(self.ti.e_estoque)
        self.assertEqual(Ambiente.do_estoque(), outro)

    def test_enviar_para_estoque_move_para_a_sala_de_ti(self):
        self.client.post(reverse("inventario:equipamento_estoque", args=[self.eq.pk]), {"acao": "estoque"})
        self.eq.refresh_from_db()
        self.assertEqual((self.eq.status, self.eq.ambiente), ("estoque", self.ti))
        self.assertTrue(self.eq.movimentacoes.filter(destino=self.ti).exists())

    def test_editar_status_para_estoque_tambem_move(self):
        dados = dados_equipamento(self.sala, patrimonio="ES01", status="estoque")
        self.client.post(reverse("inventario:equipamento_editar", args=[self.eq.pk]), dados)
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.ambiente, self.ti)

    def test_arrastar_do_estoque_para_outra_sala_poe_em_uso(self):
        self.eq.mudar_status("estoque", "t", None)
        self.client.post(reverse("inventario:planta_equipamento_pos", args=[self.eq.pk]),
                         json.dumps({"x": 10, "y": 10, "ambiente": self.sala.pk}), content_type="application/json")
        self.eq.refresh_from_db()
        self.assertEqual((self.eq.status, self.eq.ambiente), ("em_uso", self.sala))

    def test_retirar_do_estoque_pede_o_ambiente_de_destino(self):
        self.eq.mudar_status("estoque", "t", None)
        url = reverse("inventario:equipamento_retirar_estoque", args=[self.eq.pk])
        form = self.client.get(url).context["form"]
        self.assertNotIn(self.ti, form.fields["destino"].queryset)  # o estoque não é destino
        self.assertEqual(self.client.post(url, {"observacao": "x"}).status_code, 200)  # sem destino: volta com erro
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.status, "estoque")
        self.client.post(url, {"destino": self.sala.pk, "observacao": "Para o balcão"})
        self.eq.refresh_from_db()
        self.assertEqual((self.eq.status, self.eq.ambiente), ("em_uso", self.sala))
        mov = self.eq.movimentacoes.first()
        self.assertEqual((mov.origem, mov.destino, mov.status_novo), (self.ti, self.sala, "em_uso"))

    def test_retirar_do_estoque_so_para_equipamento_em_estoque(self):
        resp = self.client.get(reverse("inventario:equipamento_retirar_estoque", args=[self.eq.pk]))
        self.assertEqual(resp.status_code, 302)

    def test_usuario_comum_nao_envia_para_estoque(self):
        criar_usuario("comum")
        self.client.logout(); self.client.login(username="comum", password=SENHA)
        resp = self.client.post(reverse("inventario:equipamento_estoque", args=[self.eq.pk]), {"acao": "estoque"})
        self.assertEqual(resp.status_code, 403)

    def test_filtro_somente_inativos_e_todos(self):
        ina = novo_equipamento(self.sala, patrimonio="ES02", status="inativo")
        url = reverse("inventario:equipamento_lista")
        pats = lambda p: {e.patrimonio for e in self.client.get(url, p).context["equipamentos"]}
        self.assertEqual(pats({}), {"ES01"})
        self.assertEqual(pats({"status": "inativo"}), {"ES02"})
        self.assertEqual(pats({"status": "todos"}), {"ES01", "ES02"})
        self.assertEqual(pats({"inativos": "1"}), {"ES01", "ES02"})


class IconesDeCategoriaTests(BaseTestCase):
    def test_cria_categoria_com_icone_e_ele_vai_para_a_planta(self):
        self.client.post(reverse("inventario:categoria_nova"), {"nome": "Projetor", "cor": "#ff8800", "icone": "projetor"})
        self.assertEqual(CategoriaPersonalizada.objects.get(valor="projetor").icone, "projetor")
        amb = criar_ambiente("Sala P")
        novo_equipamento(amb, patrimonio="PJ1", categoria="projetor")
        dados = self.client.get(reverse("inventario:planta")).context["dados"]
        self.assertEqual(dados["icone_categoria"]["projetor"], "projetor")
        self.assertIn("projetor", dados["icones"])
        self.assertEqual(dados["equipamentos"][0]["categoria_icone"], "projetor")

    def test_sem_icone_usa_a_caixa_e_icone_invalido_e_recusado(self):
        self.client.post(reverse("inventario:categoria_nova"), {"nome": "Sem icone", "cor": "#112233"})
        self.assertEqual(CategoriaPersonalizada.objects.get(nome="Sem icone").icone, "caixa")
        resp = self.client.post(reverse("inventario:categoria_nova"), {"nome": "Ruim", "cor": "#112233", "icone": "<script>"})
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(CategoriaPersonalizada.objects.filter(nome="Ruim").exists())

    def test_campo_outro_do_equipamento_tambem_escolhe_o_icone(self):
        amb = criar_ambiente("Sala Q")
        self.client.post(reverse("inventario:equipamento_novo"),
                         dados_equipamento(amb, patrimonio="TF1", categoria="outro", categoria_outro="Telefone IP", categoria_icone="telefone"))
        self.assertEqual(CategoriaPersonalizada.objects.get(nome="Telefone IP").icone, "telefone")

    def test_editar_categoria_troca_o_icone(self):
        cat = CategoriaPersonalizada.objects.create(nome="Algo")
        self.client.post(reverse("inventario:categoria_editar", args=[cat.pk]), {"nome": "Algo", "cor": "#334455", "icone": "camera"})
        cat.refresh_from_db()
        self.assertEqual(cat.icone, "camera")
