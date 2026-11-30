import csv
import json
import mimetypes

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.views import PasswordChangeView
from django.db import transaction
from django.db.models import Count, Prefetch, ProtectedError, Q
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, ListView, TemplateView, UpdateView

from .forms import (
    AmbienteForm, CategoriaPersonalizadaForm, ChamadoForm, ConcluirChamadoForm, EquipamentoForm,
    ManutencaoForm, MovimentacaoForm, PlantaFundoForm, RetirarEstoqueForm, UsuarioCriarForm,
)
from . import icones
from .models import (
    Ambiente, CategoriaPersonalizada, Chamado, Equipamento, Movimentacao, Perfil, PlantaFundo,
    catalogo_categorias, icones_das_categorias,
)
from .permissoes import (
    AdminRequeridoMixin, EditorRequeridoMixin, admin_requerido, e_admin, e_editor, editor_requerido,
    editor_requerido_json, admin_requerido_json, papel_do_usuario, pode_ver_manutencao,
)

User = get_user_model()


# ---------- usuários (criados e gerenciados pelo administrador)
class UsuarioListView(AdminRequeridoMixin, ListView):
    model = User
    template_name = "inventario/usuarios.html"
    context_object_name = "usuarios"

    def get_queryset(self):
        usuarios = list(User.objects.select_related("perfil").order_by("username"))
        rotulos = dict(Perfil.Papel.choices)
        for u in usuarios:
            u.papel_atual = papel_do_usuario(u)
            u.papel_exibido = rotulos[u.papel_atual]
        return usuarios

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["papeis"] = Perfil.Papel.choices
        return ctx


class UsuarioCreateView(AdminRequeridoMixin, CreateView):
    form_class = UsuarioCriarForm
    template_name = "inventario/form.html"
    success_url = reverse_lazy("inventario:usuarios")
    extra_context = {"titulo": "Novo usuário"}

    def form_valid(self, form):
        resposta = super().form_valid(form)
        messages.success(self.request, f"Usuário {self.object.username} criado. Passe a senha inicial a ele com segurança.")
        return resposta


@require_POST
@admin_requerido
def usuario_papel(request, pk):
    usuario = get_object_or_404(User, pk=pk)
    papel = request.POST.get("papel", "")
    if papel not in dict(Perfil.Papel.choices):
        messages.error(request, "Perfil inválido.")
    elif usuario.is_superuser:
        messages.error(request, "Superusuário é sempre administrador.")
    elif usuario == request.user and papel != Perfil.Papel.ADMIN:
        messages.error(request, "Você não pode remover o seu próprio acesso de administrador.")
    else:
        Perfil.objects.update_or_create(user=usuario, defaults={"papel": papel})
        messages.success(request, f"Perfil de {usuario.username} atualizado.")
    return redirect("inventario:usuarios")


@require_POST
@admin_requerido
def usuario_ativo(request, pk):
    """Desativa ou reativa uma conta (sem apagar o histórico dela)."""
    usuario = get_object_or_404(User, pk=pk)
    if usuario == request.user:
        messages.error(request, "Você não pode desativar a sua própria conta.")
    elif usuario.is_superuser:
        messages.error(request, "Superusuário não pode ser desativado por aqui.")
    else:
        usuario.is_active = not usuario.is_active
        usuario.save(update_fields=["is_active"])
        messages.success(request, f"Conta de {usuario.username} {'reativada' if usuario.is_active else 'desativada'}.")
    return redirect("inventario:usuarios")


class SenhaView(PasswordChangeView):
    template_name = "inventario/form.html"
    success_url = reverse_lazy("inventario:home")
    extra_context = {"titulo": "Alterar minha senha"}

    def form_valid(self, form):
        messages.success(self.request, "Senha alterada.")
        return super().form_valid(form)


# ---------- exclusão (equipamentos: técnico e administrador; ambientes e categorias: só administrador)
class ExcluirView(EditorRequeridoMixin, View):
    """Confirmação e exclusão de um registro."""

    model = None
    url_sucesso = None
    aviso = ""
    template_name = "inventario/confirmar_exclusao.html"

    def url_cancelar(self, objeto):
        return reverse(self.url_sucesso)

    def bloqueio(self, objeto):
        """Retorna um texto se o registro não puder ser excluído; senão, None."""
        return None

    def get(self, request, pk):
        objeto = get_object_or_404(self.model, pk=pk)
        return render(request, self.template_name, {
            "objeto": objeto, "aviso": self.aviso, "cancelar_url": self.url_cancelar(objeto),
            "bloqueio": self.bloqueio(objeto),
        })

    def post(self, request, pk):
        objeto = get_object_or_404(self.model, pk=pk)
        motivo = self.bloqueio(objeto)
        if motivo:
            messages.error(request, motivo)
            return redirect(self.url_cancelar(objeto))
        rotulo = str(objeto)
        try:
            objeto.delete()
        except ProtectedError:
            messages.error(request, "Não foi possível excluir: há registros que dependem deste item.")
            return redirect(self.url_cancelar(objeto))
        messages.success(request, f"{rotulo} foi excluído.")
        return redirect(self.url_sucesso)


class EquipamentoExcluirView(ExcluirView):
    model = Equipamento
    url_sucesso = "inventario:equipamento_lista"
    aviso = "Isso apaga também o histórico de manutenção, de movimentação e os chamados deste equipamento. Para apenas tirá-lo de uso, prefira inativar."

    def url_cancelar(self, objeto):
        return objeto.get_absolute_url()


class AmbienteExcluirView(AdminRequeridoMixin, ExcluirView):
    model = Ambiente
    url_sucesso = "inventario:ambiente_lista"
    aviso = "Só é possível excluir ambientes sem equipamentos e sem histórico de movimentação."

    def bloqueio(self, objeto):
        if objeto.equipamentos.exists():
            return "Este ambiente ainda tem equipamentos. Mova ou exclua os equipamentos antes."
        if Movimentacao.objects.filter(Q(origem=objeto) | Q(destino=objeto)).exists():
            return "Este ambiente aparece no histórico de movimentação e não pode ser excluído."
        return None


class CategoriaExcluirView(AdminRequeridoMixin, ExcluirView):
    model = CategoriaPersonalizada
    url_sucesso = "inventario:categoria_lista"
    aviso = "Só é possível excluir categorias que nenhum equipamento usa."

    def bloqueio(self, objeto):
        if Equipamento.objects.filter(categoria=objeto.valor).exists():
            return "Há equipamentos usando esta categoria."
        return None


# ---------- ambientes
class AmbienteListView(AdminRequeridoMixin, ListView):
    model = Ambiente
    template_name = "inventario/ambiente_lista.html"
    context_object_name = "ambientes"


class AmbienteCreateView(AdminRequeridoMixin, CreateView):
    model = Ambiente
    form_class = AmbienteForm
    template_name = "inventario/form.html"
    success_url = reverse_lazy("inventario:ambiente_lista")
    extra_context = {"titulo": "Novo ambiente"}

    def form_valid(self, form):
        messages.success(self.request, "Ambiente cadastrado com sucesso.")
        return super().form_valid(form)


class AmbienteUpdateView(AdminRequeridoMixin, UpdateView):
    model = Ambiente
    form_class = AmbienteForm
    template_name = "inventario/form.html"
    success_url = reverse_lazy("inventario:ambiente_lista")
    extra_context = {"titulo": "Editar ambiente"}

    def form_valid(self, form):
        messages.success(self.request, "Ambiente atualizado.")
        return super().form_valid(form)


# ---------- categorias personalizadas
class CategoriaListView(EditorRequeridoMixin, ListView):
    model = CategoriaPersonalizada
    template_name = "inventario/categoria_lista.html"
    context_object_name = "personalizadas"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["padrao"] = Equipamento.Categoria.choices
        ctx["padrao_icones"] = [(v, r, icones.svg(icones.ICONE_DAS_CATEGORIAS_PADRAO.get(v, icones.ICONE_PADRAO))) for v, r in Equipamento.Categoria.choices]
        return ctx


class CategoriaCreateView(EditorRequeridoMixin, CreateView):
    model = CategoriaPersonalizada
    form_class = CategoriaPersonalizadaForm
    template_name = "inventario/form.html"
    success_url = reverse_lazy("inventario:categoria_lista")
    extra_context = {"titulo": "Nova categoria"}

    def form_valid(self, form):
        messages.success(self.request, "Categoria criada. Ela já aparece ao cadastrar equipamentos.")
        return super().form_valid(form)


class CategoriaUpdateView(EditorRequeridoMixin, UpdateView):
    model = CategoriaPersonalizada
    form_class = CategoriaPersonalizadaForm
    template_name = "inventario/form.html"
    success_url = reverse_lazy("inventario:categoria_lista")
    extra_context = {"titulo": "Editar categoria"}

    def form_valid(self, form):
        messages.success(self.request, "Categoria atualizada.")
        return super().form_valid(form)


# ---------- planta
class PlantaView(TemplateView):
    """Função principal: planta 2D interativa (ambientes e equipamentos posicionáveis)."""

    template_name = "inventario/planta.html"

    @staticmethod
    def _fundo():
        url = _fundo_url()
        return {"url": url} if url else None

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ambientes = []
        sem_posicao = 0
        for a in Ambiente.objects.all():
            if None in (a.planta_x, a.planta_y, a.planta_largura, a.planta_altura):
                i = sem_posicao
                sem_posicao += 1
                x, y, w, h = 2 + (i % 3) * 33, 2 + (i // 3) * 32, 30, 28
            else:
                x, y, w, h = a.planta_x, a.planta_y, a.planta_largura, a.planta_altura
            ambientes.append({"id": a.pk, "nome": a.nome, "tipo": a.get_tipo_display(), "tipo_valor": a.tipo, "x": x, "y": y, "w": w, "h": h, "chamados": 0})

        catalogo = {valor: (rotulo, cor) for valor, rotulo, cor in catalogo_categorias()}
        mapa_icones = icones_das_categorias()
        ativos = (
            Equipamento.objects.exclude(status=Equipamento.Status.INATIVO)
            .annotate(chamados_ativos=Count(
                "chamados", filter=Q(chamados__status__in=[Chamado.Status.ABERTO, Chamado.Status.EM_ATENDIMENTO])
            ))
            .order_by("patrimonio")
        )
        equipamentos = []
        for e in ativos:
            rotulo, cor = catalogo.get(e.categoria, (e.categoria, "#757575"))
            equipamentos.append({
                "id": e.pk,
                "patrimonio": e.patrimonio,
                "nome": e.nome,
                "fabricante": e.fabricante,
                "modelo": e.modelo,
                "numero_serie": e.numero_serie,
                "observacoes": e.observacoes,
                "categoria": e.categoria,
                "categoria_label": rotulo,
                "categoria_cor": cor,
                "categoria_icone": mapa_icones.get(e.categoria, icones.ICONE_PADRAO),
                "status": e.status,
                "status_label": e.get_status_display(),
                "ambiente": e.ambiente_id,
                "x": e.planta_x,
                "y": e.planta_y,
                "chamados_abertos": e.chamados_ativos,
                "url": e.get_absolute_url(),
            })

        por_ambiente = {}
        for e in equipamentos:
            por_ambiente[e["ambiente"]] = por_ambiente.get(e["ambiente"], 0) + e["chamados_abertos"]
        for a in ambientes:
            a["chamados"] = por_ambiente.get(a["id"], 0)

        contagem = dict(
            Equipamento.objects.exclude(status=Equipamento.Status.INATIVO)
            .values_list("status").annotate(n=Count("id"))
        )
        ctx["resumo"] = {
            "ambientes": len(ambientes),
            "ativos": sum(contagem.values()),
            "em_uso": contagem.get(Equipamento.Status.EM_USO, 0),
            "estoque": contagem.get(Equipamento.Status.ESTOQUE, 0),
            "manutencao": contagem.get(Equipamento.Status.MANUTENCAO, 0),
            "chamados": sum(por_ambiente.values()),
        }
        ctx["dados"] = {
            "ambientes": ambientes,
            "equipamentos": equipamentos,
            "categorias": [list(c) for c in catalogo_categorias()],
            "icones": icones.tracos_json(),
            "icone_categoria": mapa_icones,
            "pode_editar": e_editor(self.request.user),
            "pode_editar_ambientes": e_admin(self.request.user),
            "fundo": self._fundo(),
            "urls": {
                "ambiente": reverse("inventario:planta_ambiente_pos", args=[0]),
                "equipamento": reverse("inventario:planta_equipamento_pos", args=[0]),
                "chamado_novo": reverse("inventario:chamado_novo", args=[0]),
                "ambiente_editar": reverse("inventario:ambiente_editar", args=[0]),
            },
            "estoque": (lambda a: a.pk if a else None)(Ambiente.do_estoque()),
        }
        return ctx


def _fundo_url():
    fundo = PlantaFundo.atual()
    if not fundo or not fundo.imagem:
        return None
    return reverse("inventario:planta_fundo_imagem") + f"?v={int(fundo.atualizado_em.timestamp())}"


def _json_body(request):
    try:
        return json.loads(request.body or b"{}")
    except (ValueError, TypeError):
        return None


@require_POST
@admin_requerido_json
def planta_ambiente_posicao(request, pk):
    """Salva posição e tamanho do ambiente na planta (em %)."""
    ambiente = get_object_or_404(Ambiente, pk=pk)
    corpo = _json_body(request)
    try:
        x, y, w, h = (int(round(float(corpo[k]))) for k in ("x", "y", "largura", "altura"))
    except (TypeError, KeyError, ValueError):
        return JsonResponse({"erro": "dados inválidos"}, status=400)
    if w < 5 or h < 5 or x < 0 or y < 0 or x + w > 100 or y + h > 100:
        return JsonResponse({"erro": "posição fora da planta"}, status=400)
    ambiente.planta_x, ambiente.planta_y, ambiente.planta_largura, ambiente.planta_altura = x, y, w, h
    ambiente.save(update_fields=["planta_x", "planta_y", "planta_largura", "planta_altura"])
    return JsonResponse({"ok": True})


@require_POST
@editor_requerido_json
def planta_equipamento_posicao(request, pk):
    """Salva a posição do equipamento dentro do ambiente; se vier 'ambiente', atualiza a localização."""
    equipamento = get_object_or_404(Equipamento, pk=pk)
    corpo = _json_body(request)
    try:
        x, y = float(corpo["x"]), float(corpo["y"])
    except (TypeError, KeyError, ValueError):
        return JsonResponse({"erro": "dados inválidos"}, status=400)
    if not (0 <= x <= 100 and 0 <= y <= 100):
        return JsonResponse({"erro": "posição fora do ambiente"}, status=400)
    novo = None
    if corpo.get("ambiente") is not None:
        try:
            novo = Ambiente.objects.get(pk=int(corpo["ambiente"]))
        except (TypeError, ValueError, Ambiente.DoesNotExist):
            return JsonResponse({"erro": "ambiente inválido"}, status=400)
    with transaction.atomic():
        if novo is not None:
            novo_status = None
            estoque = Ambiente.do_estoque()
            if equipamento.status == Equipamento.Status.ESTOQUE and estoque and novo.pk != estoque.pk:
                novo_status = Equipamento.Status.EM_USO  # saiu do estoque: passa a estar em uso
            equipamento.mover_para(novo, "Movido na planta", novo_status=novo_status, usuario=request.user)
        equipamento.planta_x, equipamento.planta_y = x, y
        equipamento.save(update_fields=["planta_x", "planta_y", "atualizado_em"])
    return JsonResponse({"ok": True})


class PlantaFundoView(AdminRequeridoMixin, View):
    """Envio da imagem da planta real do local (fundo da planta interativa)."""

    template_name = "inventario/planta_fundo.html"

    def _render(self, request, form):
        return render(request, self.template_name, {"form": form, "fundo_url": _fundo_url()})

    def get(self, request):
        return self._render(request, PlantaFundoForm())

    def post(self, request):
        form = PlantaFundoForm(request.POST, request.FILES)
        if not form.is_valid():
            return self._render(request, form)
        novo = PlantaFundo.objects.create(imagem=form.cleaned_data["imagem"])
        for antigo in PlantaFundo.objects.exclude(pk=novo.pk):
            antigo.imagem.delete(save=False)
            antigo.delete()
        messages.success(request, "Imagem da planta atualizada. Posicione os ambientes sobre ela no modo edição.")
        return redirect("inventario:planta")


@require_POST
@admin_requerido
def planta_fundo_remover(request):
    for fundo in PlantaFundo.objects.all():
        fundo.imagem.delete(save=False)
        fundo.delete()
    messages.success(request, "Imagem de fundo removida.")
    return redirect("inventario:planta")


def planta_fundo_imagem(request):
    """Entrega a imagem de fundo (só para usuários logados; o arquivo não fica público)."""
    fundo = PlantaFundo.atual()
    if not fundo or not fundo.imagem:
        raise Http404
    try:
        arquivo = fundo.imagem.open("rb")
    except FileNotFoundError:
        raise Http404
    tipo = mimetypes.guess_type(fundo.imagem.name)[0] or "application/octet-stream"
    resposta = FileResponse(arquivo, content_type=tipo)
    resposta["Cache-Control"] = "private, max-age=3600"
    resposta["X-Content-Type-Options"] = "nosniff"
    resposta["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; sandbox"  # SVG nunca executa script
    return resposta


# ---------- equipamentos
def filtrar_equipamentos(params):
    """Filtro único usado pela lista e pela exportação CSV (busca, categoria e inativos)."""
    qs = Equipamento.objects.select_related("ambiente")
    q = params.get("q", "").strip()
    categoria = params.get("categoria", "")
    if q:
        qs = qs.filter(
            Q(patrimonio__icontains=q)
            | Q(nome__icontains=q)
            | Q(modelo__icontains=q)
            | Q(categoria__icontains=q)
        )
    if categoria:
        qs = qs.filter(categoria=categoria)
    status = params.get("status", "")
    if params.get("inativos") or status == "todos":
        pass  # tudo, inclusive inativos
    elif status in dict(Equipamento.Status.choices):
        qs = qs.filter(status=status)  # inclusive "inativo": só os inativos
    else:
        qs = qs.exclude(status=Equipamento.Status.INATIVO)
    return qs


class EquipamentoListView(ListView):
    """US03 — lista com busca por identificação, nome/modelo ou categoria."""

    model = Equipamento
    template_name = "inventario/equipamento_lista.html"
    context_object_name = "equipamentos"
    paginate_by = 20

    def get_queryset(self):
        return filtrar_equipamentos(self.request.GET)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["q"] = self.request.GET.get("q", "")
        ctx["categoria_sel"] = self.request.GET.get("categoria", "")
        ctx["inativos"] = bool(self.request.GET.get("inativos"))
        status = self.request.GET.get("status", "")
        ctx["status_sel"] = "todos" if ctx["inativos"] else status
        ctx["status_opcoes"] = list(Equipamento.Status.choices)
        ctx["categorias"] = [(valor, rotulo) for valor, rotulo, _ in catalogo_categorias()]
        return ctx


class EquipamentoDetailView(DetailView):
    model = Equipamento
    template_name = "inventario/equipamento_detalhe.html"
    context_object_name = "equipamento"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # histórico de manutenção e ação executada: só técnico e administrador (nem chega ao template para os demais)
        ctx["manutencoes"] = (
            self.object.manutencoes.select_related("usuario") if pode_ver_manutencao(self.request.user) else []
        )
        ctx["movimentacoes"] = (
            self.object.movimentacoes.select_related("origem", "destino", "usuario") if e_editor(self.request.user) else []
        )
        chamados = self.object.chamados.select_related("aberto_por")
        ctx["chamados"] = chamados if e_editor(self.request.user) else chamados.filter(aberto_por=self.request.user)
        return ctx


class EquipamentoCreateView(EditorRequeridoMixin, CreateView):
    model = Equipamento
    form_class = EquipamentoForm
    template_name = "inventario/form.html"
    extra_context = {"titulo": "Novo equipamento"}

    def form_valid(self, form):
        messages.success(self.request, "Equipamento cadastrado com sucesso.")
        resposta = super().form_valid(form)
        destino = self.object.garantir_local_do_estoque(self.request.user)
        if destino:
            messages.info(self.request, f"Como está em estoque, o equipamento foi colocado em {destino}.")
        return resposta


class EquipamentoUpdateView(EditorRequeridoMixin, UpdateView):
    model = Equipamento
    form_class = EquipamentoForm
    template_name = "inventario/form.html"
    extra_context = {"titulo": "Editar equipamento"}

    def form_valid(self, form):
        origem_id = form.initial.get("ambiente")
        status_anterior = form.initial.get("status", "")
        resposta = super().form_valid(form)
        mudou_ambiente = "ambiente" in form.changed_data and origem_id
        mudou_status = "status" in form.changed_data and status_anterior
        if mudou_ambiente or mudou_status:
            Movimentacao.objects.create(
                equipamento=self.object, origem_id=origem_id or self.object.ambiente_id, destino=self.object.ambiente,
                observacao="Alterado na edição do equipamento",
                status_anterior=status_anterior, status_novo=self.object.status, usuario=self.request.user,
            )
        if mudou_ambiente:
            self.object.planta_x = self.object.planta_y = None
            self.object.save(update_fields=["planta_x", "planta_y"])
        messages.success(self.request, "Equipamento atualizado.")
        destino = self.object.garantir_local_do_estoque(self.request.user)
        if destino:
            messages.info(self.request, f"Como está em estoque, o equipamento foi movido para {destino}.")
        return resposta


class ManutencaoCreateView(EditorRequeridoMixin, CreateView):
    """US08 — registra manutenção vinculada ao equipamento."""

    form_class = ManutencaoForm
    template_name = "inventario/form.html"

    def dispatch(self, request, *args, **kwargs):
        self.equipamento = get_object_or_404(Equipamento, pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["titulo"] = f"Registrar manutenção — {self.equipamento.patrimonio}"
        return ctx

    def form_valid(self, form):
        form.instance.equipamento = self.equipamento
        form.instance.usuario = self.request.user
        messages.success(self.request, "Manutenção registrada.")
        return super().form_valid(form)

    def get_success_url(self):
        return self.equipamento.get_absolute_url()


class EquipamentoMoverView(EditorRequeridoMixin, View):
    """US09 — muda o equipamento de ambiente (e opcionalmente de status) e registra no histórico."""

    template_name = "inventario/form.html"

    def _render(self, request, equipamento, form):
        return render(request, self.template_name, {
            "form": form,
            "titulo": f"Mover {equipamento.patrimonio} para outro ambiente (hoje em {equipamento.ambiente})",
        })

    def get(self, request, pk):
        equipamento = get_object_or_404(Equipamento, pk=pk)
        return self._render(request, equipamento, MovimentacaoForm(equipamento=equipamento))

    def post(self, request, pk):
        equipamento = get_object_or_404(Equipamento, pk=pk)
        form = MovimentacaoForm(request.POST, equipamento=equipamento)
        if not form.is_valid():
            return self._render(request, equipamento, form)
        destino = form.cleaned_data["destino"]
        equipamento.mover_para(
            destino, form.cleaned_data["observacao"].strip(),
            novo_status=form.cleaned_data["status"] or None, usuario=request.user,
        )
        messages.success(request, f"{equipamento.patrimonio} foi movido para {destino}.")
        equipamento.garantir_local_do_estoque(request.user)
        return redirect(equipamento.get_absolute_url())


class EquipamentoEstoqueView(EditorRequeridoMixin, View):
    """Envia o equipamento para o estoque: ele passa a "Em estoque" e vai para o ambiente do estoque (Sala de TI)."""

    def post(self, request, pk):
        equipamento = get_object_or_404(Equipamento, pk=pk)
        if equipamento.esta_inativo:
            messages.error(request, "Equipamento inativo não pode ser movimentado.")
        else:
            estoque = Ambiente.do_estoque()
            if estoque is None:
                messages.error(request, "Defina qual ambiente é o do estoque (marque a opção na edição do ambiente, por exemplo a Sala de TI).")
            elif equipamento.status != Equipamento.Status.ESTOQUE:
                equipamento.mudar_status(Equipamento.Status.ESTOQUE, "Enviado ao estoque", request.user)
                messages.success(request, f"{equipamento.patrimonio} foi enviado ao estoque ({estoque}).")
        return redirect(equipamento.get_absolute_url())


class EquipamentoRetirarEstoqueView(EditorRequeridoMixin, View):
    """Tira o equipamento do estoque escolhendo para qual ambiente ele vai (passa a "Em uso")."""

    template_name = "inventario/form.html"

    def _render(self, request, equipamento, form):
        return render(request, self.template_name, {"form": form, "titulo": f"Retirar {equipamento.patrimonio} do estoque"})

    def _equipamento(self, pk):
        equipamento = get_object_or_404(Equipamento, pk=pk)
        return equipamento

    def get(self, request, pk):
        equipamento = self._equipamento(pk)
        if equipamento.status != Equipamento.Status.ESTOQUE:
            messages.error(request, "Este equipamento não está em estoque.")
            return redirect(equipamento.get_absolute_url())
        return self._render(request, equipamento, RetirarEstoqueForm(equipamento=equipamento))

    def post(self, request, pk):
        equipamento = self._equipamento(pk)
        if equipamento.status != Equipamento.Status.ESTOQUE:
            messages.error(request, "Este equipamento não está em estoque.")
            return redirect(equipamento.get_absolute_url())
        form = RetirarEstoqueForm(request.POST, equipamento=equipamento)
        if not form.is_valid():
            return self._render(request, equipamento, form)
        destino = form.cleaned_data["destino"]
        observacao = form.cleaned_data["observacao"].strip() or "Retirado do estoque"
        if destino.pk == equipamento.ambiente_id:
            equipamento.mudar_status(Equipamento.Status.EM_USO, observacao, request.user)
        else:
            equipamento.mover_para(destino, observacao, novo_status=Equipamento.Status.EM_USO, usuario=request.user)
        messages.success(request, f"{equipamento.patrimonio} saiu do estoque e foi para {destino}.")
        return redirect(equipamento.get_absolute_url())


class EquipamentoInativarView(EditorRequeridoMixin, View):
    """US04 — inativa com confirmação; para apagar de vez, só o administrador."""

    template_name = "inventario/equipamento_inativar.html"

    def get(self, request, pk):
        equipamento = get_object_or_404(Equipamento, pk=pk)
        return render(request, self.template_name, {"equipamento": equipamento})

    def post(self, request, pk):
        equipamento = get_object_or_404(Equipamento, pk=pk)
        equipamento.mudar_status(Equipamento.Status.INATIVO, "Equipamento inativado", request.user)
        messages.success(request, f"{equipamento.patrimonio} foi inativado (o registro foi mantido).")
        return redirect("inventario:equipamento_lista")


# ---------- chamados de manutenção
class ChamadoListView(ListView):
    model = Chamado
    template_name = "inventario/chamado_lista.html"
    context_object_name = "chamados"
    paginate_by = 20

    def get_queryset(self):
        qs = Chamado.objects.select_related("equipamento", "aberto_por", "responsavel")
        if not e_editor(self.request.user):
            qs = qs.filter(aberto_por=self.request.user)  # usuário comum só vê os chamados que abriu
        status = self.request.GET.get("status", "")
        if status == "ativos":
            qs = qs.filter(status__in=[Chamado.Status.ABERTO, Chamado.Status.EM_ATENDIMENTO])
        elif status in dict(Chamado.Status.choices):
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["status_sel"] = self.request.GET.get("status", "")
        ctx["status_opcoes"] = Chamado.Status.choices
        return ctx


class ChamadoCreateView(CreateView):
    """Qualquer usuário logado pode abrir um chamado de manutenção."""

    form_class = ChamadoForm
    template_name = "inventario/form.html"

    def dispatch(self, request, *args, **kwargs):
        self.equipamento = get_object_or_404(Equipamento, pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["titulo"] = f"Abrir chamado de manutenção — {self.equipamento.patrimonio}"
        return ctx

    def form_valid(self, form):
        form.instance.equipamento = self.equipamento
        form.instance.aberto_por = self.request.user
        messages.success(self.request, "Chamado aberto. Um técnico vai atender.")
        return super().form_valid(form)


class ChamadoDetailView(DetailView):
    model = Chamado
    template_name = "inventario/chamado_detalhe.html"
    context_object_name = "chamado"

    def get_queryset(self):
        qs = Chamado.objects.all()
        return qs if e_editor(self.request.user) else qs.filter(aberto_por=self.request.user)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["concluir_form"] = ConcluirChamadoForm()
        return ctx


def _transicao(request, pk, acao):
    chamado = get_object_or_404(Chamado, pk=pk)
    try:
        if acao == "iniciar":
            chamado.iniciar(request.user)
            messages.success(request, "Atendimento iniciado: o equipamento passou para Em manutenção.")
        elif acao == "cancelar":
            chamado.cancelar(request.user)
            messages.success(request, "Chamado cancelado.")
        else:
            form = ConcluirChamadoForm(request.POST)
            if not form.is_valid():
                messages.error(request, "Descreva a resolução para concluir o chamado.")
                return redirect(chamado)
            chamado.concluir(request.user, form.cleaned_data["resolucao"])
            messages.success(request, "Chamado concluído e manutenção registrada no histórico do equipamento.")
    except ValueError as erro:
        messages.error(request, str(erro))
    return redirect(chamado)


@require_POST
@editor_requerido
def chamado_iniciar(request, pk):
    return _transicao(request, pk, "iniciar")


@require_POST
@editor_requerido
def chamado_concluir(request, pk):
    return _transicao(request, pk, "concluir")


@require_POST
@editor_requerido
def chamado_cancelar(request, pk):
    return _transicao(request, pk, "cancelar")


# ---------- exportação
CSV_COLUNAS = [
    "Patrimônio", "Nome", "Categoria", "Fabricante", "Modelo",
    "Número de série", "Status", "Ambiente", "Observações",
]


def _celula_segura(valor):
    """Evita injeção de fórmula ao abrir no Excel (células que começam com = + - @)."""
    texto = "" if valor is None else str(valor)
    return "'" + texto if texto[:1] in ("=", "+", "-", "@", "\t", "\r") else texto


@editor_requerido
def exportar_csv(request):
    """US10 — exporta o inventário em CSV (abre direto no Excel), respeitando os filtros da lista."""
    resposta = HttpResponse(content_type="text/csv; charset=utf-8")
    nome = f"inventario_sigat_{timezone.localdate():%Y-%m-%d}.csv"
    resposta["Content-Disposition"] = f'attachment; filename="{nome}"'
    resposta.write("\ufeff")  # BOM: o Excel reconhece acentos corretamente
    escritor = csv.writer(resposta, delimiter=";")  # ';' é o separador padrão do Excel em pt-BR
    escritor.writerow(CSV_COLUNAS)
    for e in filtrar_equipamentos(request.GET).order_by("patrimonio"):
        escritor.writerow([
            _celula_segura(v)
            for v in (
                e.patrimonio, e.nome, e.categoria_nome, e.fabricante, e.modelo,
                e.numero_serie, e.get_status_display(), e.ambiente.nome, e.observacoes,
            )
        ])
    return resposta
