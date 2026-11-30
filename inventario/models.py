from django.conf import settings
from django.db import models, transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.text import slugify

from . import icones


class Perfil(models.Model):
    """Perfil de acesso: administrador, técnico ou usuário comum."""

    class Papel(models.TextChoices):
        ADMIN = "admin", "Administrador"
        TECNICO = "tecnico", "Técnico"
        USUARIO = "usuario", "Usuário"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil")
    papel = models.CharField("perfil de acesso", max_length=10, choices=Papel.choices, default=Papel.USUARIO)

    class Meta:
        verbose_name = "perfil de acesso"
        verbose_name_plural = "perfis de acesso"

    def __str__(self):
        return f"{self.user} — {self.get_papel_display()}"


class Ambiente(models.Model):
    """US01 — ambientes e setores onde os equipamentos ficam instalados."""

    class Tipo(models.TextChoices):
        SETOR = "setor", "Setor"
        SALA = "sala", "Sala"
        ATENDIMENTO = "atendimento", "Ponto de atendimento"
        DEPOSITO = "deposito", "Depósito / estoque"
        OUTRO = "outro", "Outro"

    nome = models.CharField("nome", max_length=100, unique=True)
    tipo = models.CharField("tipo", max_length=20, choices=Tipo.choices, default=Tipo.SETOR)
    descricao = models.TextField("descrição", blank=True)
    # Posição na planta 2D, em % da largura/altura da planta (0–100). Vazio = posicionamento automático.
    planta_x = models.PositiveSmallIntegerField("posição X na planta (%)", null=True, blank=True)
    planta_y = models.PositiveSmallIntegerField("posição Y na planta (%)", null=True, blank=True)
    planta_largura = models.PositiveSmallIntegerField("largura na planta (%)", null=True, blank=True)
    planta_altura = models.PositiveSmallIntegerField("altura na planta (%)", null=True, blank=True)
    e_estoque = models.BooleanField(
        "é o ambiente do estoque (ex.: Sala de TI)", default=False,
        help_text="Equipamentos com status \"Em estoque\" ficam sempre neste ambiente. Só um ambiente pode ser o do estoque.",
    )

    class Meta:
        ordering = ["nome"]
        verbose_name = "ambiente"
        verbose_name_plural = "ambientes"

    def __str__(self):
        return self.nome

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.e_estoque:  # só um ambiente de estoque
            Ambiente.objects.exclude(pk=self.pk).filter(e_estoque=True).update(e_estoque=False)

    @classmethod
    def do_estoque(cls):
        """Ambiente onde ficam os equipamentos em estoque: o marcado como estoque ou, na falta, "Sala de TI"."""
        return cls.objects.filter(e_estoque=True).first() or cls.objects.filter(nome__iexact="Sala de TI").first()


class CategoriaPersonalizada(models.Model):
    """Categorias criadas pelos usuários, além das categorias padrão do sistema."""

    nome = models.CharField("nome", max_length=40, unique=True)
    valor = models.SlugField("identificador", max_length=40, unique=True, editable=False)
    cor = models.CharField("cor na planta", max_length=7, default="#6b7280")
    icone = models.CharField("ícone", max_length=20, choices=icones.CHOICES, default=icones.ICONE_PADRAO)

    class Meta:
        ordering = ["nome"]
        verbose_name = "categoria personalizada"
        verbose_name_plural = "categorias personalizadas"

    def __str__(self):
        return self.nome

    @property
    def icone_svg(self):
        return icones.svg(self.icone)

    def save(self, *args, **kwargs):
        if not self.valor:
            self.valor = slugify(self.nome)[:40]
        super().save(*args, **kwargs)


class Equipamento(models.Model):
    """US02–US04 — ativo de TI do inventário."""

    class Categoria(models.TextChoices):
        COMPUTADOR = "computador", "Computador"
        NOTEBOOK = "notebook", "Notebook"
        MONITOR = "monitor", "Monitor"
        IMPRESSORA = "impressora", "Impressora / scanner"
        REDE = "rede", "Equipamento de rede"
        PERIFERICO = "periferico", "Periférico"
        OUTRO = "outro", "Outro"

    class Status(models.TextChoices):
        EM_USO = "em_uso", "Em uso"
        ESTOQUE = "estoque", "Em estoque"
        MANUTENCAO = "manutencao", "Em manutenção"
        INATIVO = "inativo", "Inativo"

    patrimonio = models.CharField("identificação / patrimônio", max_length=30, unique=True)
    nome = models.CharField("nome", max_length=100, blank=True)
    # Categorias padrão (Categoria.choices) ou o identificador de uma CategoriaPersonalizada.
    categoria = models.CharField("categoria", max_length=40)
    fabricante = models.CharField("fabricante", max_length=60)
    modelo = models.CharField("modelo", max_length=80)
    numero_serie = models.CharField("número de série", max_length=80)
    status = models.CharField("status", max_length=20, choices=Status.choices, default=Status.EM_USO)
    ambiente = models.ForeignKey(
        Ambiente,
        verbose_name="ambiente",
        on_delete=models.PROTECT,
        related_name="equipamentos",
    )
    observacoes = models.TextField("observações", blank=True)
    # Posição do item dentro do ambiente na planta, em % da caixa do ambiente (0–100). Vazio = automático.
    planta_x = models.FloatField("posição X no ambiente (%)", null=True, blank=True)
    planta_y = models.FloatField("posição Y no ambiente (%)", null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["patrimonio"]
        verbose_name = "equipamento"
        verbose_name_plural = "equipamentos"

    def __str__(self):
        return f"{self.patrimonio} — {self.nome or self.modelo}"

    @property
    def esta_inativo(self):
        return self.status == self.Status.INATIVO

    @property
    def categoria_nome(self):
        """Nome legível da categoria (padrão ou personalizada)."""
        padrao = dict(self.Categoria.choices)
        if self.categoria in padrao:
            return padrao[self.categoria]
        nome = CategoriaPersonalizada.objects.filter(valor=self.categoria).values_list("nome", flat=True).first()
        return nome or self.categoria

    def get_absolute_url(self):
        return reverse("inventario:equipamento_detalhe", args=[self.pk])

    def mudar_status(self, novo_status, observacao="", usuario=None):
        """Troca o status e registra no histórico de movimentação (no mesmo ambiente)."""
        if not novo_status or novo_status == self.status:
            return None
        movimentacao = Movimentacao.objects.create(
            equipamento=self, origem=self.ambiente, destino=self.ambiente, observacao=observacao,
            status_anterior=self.status, status_novo=novo_status, usuario=usuario,
        )
        self.status = novo_status
        self.save(update_fields=["status", "atualizado_em"])
        self.garantir_local_do_estoque(usuario)
        return movimentacao

    def garantir_local_do_estoque(self, usuario=None):
        """Regra do estoque: equipamento "Em estoque" fica no ambiente do estoque (Sala de TI). Retorna o ambiente, se moveu."""
        if self.status != self.Status.ESTOQUE:
            return None
        destino = Ambiente.do_estoque()
        if destino is None or destino.pk == self.ambiente_id:
            return None
        self.mover_para(destino, "Enviado ao estoque (movido para o ambiente do estoque)", usuario=usuario)
        return destino

    def mover_para(self, destino, observacao="", novo_status=None, usuario=None):
        """US09 — troca o ambiente (e, se pedido, o status) e registra tudo no histórico de movimentação."""
        if destino.pk == self.ambiente_id:
            return None
        anterior = self.status
        novo = novo_status if novo_status and novo_status != anterior else anterior
        movimentacao = Movimentacao.objects.create(
            equipamento=self, origem=self.ambiente, destino=destino, observacao=observacao,
            status_anterior=anterior, status_novo=novo, usuario=usuario,
        )
        self.ambiente = destino
        self.status = novo
        self.planta_x = self.planta_y = None  # a posição antiga não vale no novo ambiente
        self.save(update_fields=["ambiente", "status", "planta_x", "planta_y", "atualizado_em"])
        return movimentacao


CORES_CATEGORIA = {
    "computador": "#1f4e8c", "notebook": "#4c78b8", "monitor": "#2e7d32", "impressora": "#8e24aa",
    "rede": "#ef6c00", "periferico": "#00838f", "outro": "#757575",
}


PALETA_CATEGORIAS = ["#e11d48", "#f59e0b", "#10b981", "#6366f1", "#14b8a6", "#a855f7", "#f97316", "#0ea5e9"]


def proxima_cor_categoria():
    """Cor automática para categorias criadas pelo campo 'Outro' do cadastro."""
    return PALETA_CATEGORIAS[CategoriaPersonalizada.objects.count() % len(PALETA_CATEGORIAS)]


def catalogo_categorias():
    """Lista de (valor, rótulo, cor): categorias padrão + personalizadas."""
    itens = [(v, rotulo, CORES_CATEGORIA.get(v, "#757575")) for v, rotulo in Equipamento.Categoria.choices]
    itens += [(c.valor, c.nome, c.cor) for c in CategoriaPersonalizada.objects.all()]
    return itens


def icones_das_categorias():
    """valor da categoria -> chave do ícone (padrão e personalizadas)."""
    mapa = dict(icones.ICONE_DAS_CATEGORIAS_PADRAO)
    mapa.update({c.valor: c.icone for c in CategoriaPersonalizada.objects.all()})
    return mapa


class Manutencao(models.Model):
    """US08 — histórico de manutenção vinculado ao ativo."""

    equipamento = models.ForeignKey(
        Equipamento, verbose_name="equipamento", on_delete=models.CASCADE, related_name="manutencoes"
    )
    data = models.DateField("data")
    problema = models.TextField("problema")
    acao = models.TextField("ação executada")
    observacao = models.TextField("observação", blank=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="registrado por", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="+",
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-data", "-id"]
        verbose_name = "manutenção"
        verbose_name_plural = "manutenções"

    def __str__(self):
        return f"{self.equipamento.patrimonio} — {self.data:%d/%m/%Y}"


class Movimentacao(models.Model):
    """US09 — histórico de movimentação entre ambientes (e mudança de status junto)."""

    equipamento = models.ForeignKey(
        Equipamento, verbose_name="equipamento", on_delete=models.CASCADE, related_name="movimentacoes"
    )
    origem = models.ForeignKey(
        Ambiente, verbose_name="origem", on_delete=models.PROTECT, related_name="saidas", null=True, blank=True
    )
    destino = models.ForeignKey(
        Ambiente, verbose_name="destino", on_delete=models.PROTECT, related_name="entradas"
    )
    observacao = models.TextField("observação", blank=True)
    status_anterior = models.CharField("status anterior", max_length=20, blank=True, default="")
    status_novo = models.CharField("status novo", max_length=20, blank=True, default="")
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="registrado por", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="+",
    )
    data = models.DateTimeField("data", auto_now_add=True)

    class Meta:
        ordering = ["-data", "-id"]
        verbose_name = "movimentação"
        verbose_name_plural = "movimentações"

    def __str__(self):
        return f"{self.equipamento.patrimonio}: {self.origem or '—'} → {self.destino}"

    @property
    def mudou_ambiente(self):
        return self.origem_id != self.destino_id

    @property
    def tipo_evento(self):
        if self.mudou_ambiente and self.mudou_status:
            return "Ambiente e status"
        if self.mudou_ambiente:
            return "Mudança de ambiente"
        if self.mudou_status:
            return "Mudança de status"
        return "Registro"

    @property
    def mudou_status(self):
        return bool(self.status_anterior) and self.status_anterior != self.status_novo

    @property
    def status_anterior_label(self):
        return dict(Equipamento.Status.choices).get(self.status_anterior, self.status_anterior)

    @property
    def status_novo_label(self):
        return dict(Equipamento.Status.choices).get(self.status_novo, self.status_novo)


class Chamado(models.Model):
    """Chamado de manutenção: aberto por qualquer usuário, atendido por técnico ou administrador."""

    class Status(models.TextChoices):
        ABERTO = "aberto", "Aberto"
        EM_ATENDIMENTO = "em_atendimento", "Em atendimento"
        CONCLUIDO = "concluido", "Concluído"
        CANCELADO = "cancelado", "Cancelado"

    class Prioridade(models.TextChoices):
        BAIXA = "baixa", "Baixa"
        MEDIA = "media", "Média"
        ALTA = "alta", "Alta"

    equipamento = models.ForeignKey(
        Equipamento, verbose_name="equipamento", on_delete=models.CASCADE, related_name="chamados"
    )
    descricao = models.TextField("descrição do problema")
    prioridade = models.CharField("prioridade", max_length=10, choices=Prioridade.choices, default=Prioridade.MEDIA)
    status = models.CharField("status", max_length=20, choices=Status.choices, default=Status.ABERTO)
    aberto_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="aberto por", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="chamados_abertos",
    )
    responsavel = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="responsável", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="chamados_atendidos",
    )
    resolucao = models.TextField("resolução", blank=True)
    status_equipamento_anterior = models.CharField(max_length=20, blank=True, default="")
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    concluido_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-criado_em", "-id"]
        verbose_name = "chamado de manutenção"
        verbose_name_plural = "chamados de manutenção"

    def __str__(self):
        return f"Chamado #{self.pk} — {self.equipamento.patrimonio}"

    def get_absolute_url(self):
        return reverse("inventario:chamado_detalhe", args=[self.pk])

    @property
    def ativo(self):
        return self.status in (self.Status.ABERTO, self.Status.EM_ATENDIMENTO)

    def _restaurar_status_do_equipamento(self, usuario, motivo):
        """Ao encerrar o atendimento, tira o equipamento de 'manutenção' (se nenhum outro chamado o mantém lá)."""
        equipamento = self.equipamento
        outro = Chamado.objects.filter(
            equipamento=equipamento, status=self.Status.EM_ATENDIMENTO
        ).exclude(pk=self.pk).exists()
        if self.status_equipamento_anterior and equipamento.status == Equipamento.Status.MANUTENCAO and not outro:
            equipamento.mudar_status(self.status_equipamento_anterior, f"Chamado #{self.pk} {motivo}", usuario)

    @transaction.atomic
    def iniciar(self, usuario):
        """Inicia o atendimento: o equipamento passa para 'Em manutenção' (e isso entra no histórico de movimentação)."""
        if self.status != self.Status.ABERTO:
            raise ValueError("Só é possível iniciar um chamado que está aberto.")
        equipamento = self.equipamento
        if equipamento.status not in (Equipamento.Status.MANUTENCAO, Equipamento.Status.INATIVO):
            self.status_equipamento_anterior = equipamento.status
            equipamento.mudar_status(
                Equipamento.Status.MANUTENCAO, f"Chamado #{self.pk}: atendimento iniciado", usuario
            )
        elif equipamento.status == Equipamento.Status.MANUTENCAO:
            # já está em manutenção por outro chamado: herda o status de origem, para o último a encerrar devolvê-lo
            outro = Chamado.objects.filter(
                equipamento=equipamento, status=self.Status.EM_ATENDIMENTO
            ).exclude(pk=self.pk).first()
            if outro:
                self.status_equipamento_anterior = outro.status_equipamento_anterior
        self.status = self.Status.EM_ATENDIMENTO
        self.responsavel = usuario
        self.save()

    @transaction.atomic
    def concluir(self, usuario, resolucao):
        """Conclui o chamado, registra a manutenção no histórico do ativo e devolve o status do equipamento."""
        if not self.ativo:
            raise ValueError("Este chamado já foi encerrado.")
        resolucao = (resolucao or "").strip()
        if not resolucao:
            raise ValueError("Descreva a resolução para concluir o chamado.")
        Manutencao.objects.create(
            equipamento=self.equipamento, data=timezone.localdate(), problema=self.descricao,
            acao=resolucao, observacao=f"Chamado #{self.pk}", usuario=usuario,
        )
        if self.status == self.Status.EM_ATENDIMENTO:
            self._restaurar_status_do_equipamento(usuario, "concluído: equipamento liberado")
        self.status = self.Status.CONCLUIDO
        self.resolucao = resolucao
        self.concluido_em = timezone.now()
        self.responsavel = self.responsavel or usuario
        self.save()

    @transaction.atomic
    def cancelar(self, usuario):
        if not self.ativo:
            raise ValueError("Este chamado já foi encerrado.")
        if self.status == self.Status.EM_ATENDIMENTO:
            self._restaurar_status_do_equipamento(usuario, "cancelado: equipamento liberado")
        self.status = self.Status.CANCELADO
        self.save()


class PlantaFundo(models.Model):
    """Imagem da planta real do local, usada como fundo da planta interativa (uma só)."""

    imagem = models.FileField("imagem da planta", upload_to="planta/")
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "imagem de fundo da planta"
        verbose_name_plural = "imagem de fundo da planta"

    def __str__(self):
        return f"Planta de fundo ({self.atualizado_em:%d/%m/%Y})"

    @classmethod
    def atual(cls):
        return cls.objects.order_by("-id").first()
