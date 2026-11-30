from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone
from django.utils.html import escape
from django.utils.safestring import mark_safe
from django.utils.text import slugify

from . import icones

from .models import (
    Ambiente, CategoriaPersonalizada, Chamado, Equipamento, Manutencao, Perfil, catalogo_categorias,
    proxima_cor_categoria,
)

User = get_user_model()


class IconePicker(forms.RadioSelect):
    """Grade de ícones para escolher (em vez de uma lista de nomes)."""

    def render(self, name, value, attrs=None, renderer=None):
        atual = value or icones.ICONE_PADRAO
        itens = []
        for chave, (rotulo, _) in icones.ICONES.items():
            marcado = " checked" if chave == atual else ""
            itens.append(
                f'<label class="ic-opt" title="{escape(rotulo)}"><input type="radio" name="{escape(name)}" value="{chave}"{marcado}>'
                f'<span class="ic-box">{icones.svg(chave)}<em>{escape(rotulo)}</em></span></label>'
            )
        return mark_safe('<span class="icone-picker">' + "".join(itens) + "</span>")

    def value_from_datadict(self, data, files, name):
        return data.get(name)


class UsuarioCriarForm(UserCreationForm):
    """Conta criada pelo administrador, com o perfil de acesso escolhido."""

    first_name = forms.CharField(label="Nome", max_length=60)
    email = forms.EmailField(label="E-mail", required=False)
    papel = forms.ChoiceField(label="Perfil de acesso", choices=Perfil.Papel.choices, initial=Perfil.Papel.USUARIO)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "email")

    def save(self, commit=True):
        usuario = super().save(commit=commit)
        if commit:
            Perfil.objects.update_or_create(user=usuario, defaults={"papel": self.cleaned_data["papel"]})
        return usuario


class AmbienteForm(forms.ModelForm):
    class Meta:
        model = Ambiente
        fields = ["nome", "tipo", "descricao", "planta_x", "planta_y", "planta_largura", "planta_altura", "e_estoque"]
        widgets = {
            "descricao": forms.Textarea(attrs={"rows": 3}),
            "planta_x": forms.NumberInput(attrs={"min": 0, "max": 100}),
            "planta_y": forms.NumberInput(attrs={"min": 0, "max": 100}),
            "planta_largura": forms.NumberInput(attrs={"min": 5, "max": 100}),
            "planta_altura": forms.NumberInput(attrs={"min": 5, "max": 100}),
        }
        help_texts = {
            "planta_x": "Opcional. Deixe os 4 campos da planta em branco para posicionar automaticamente.",
        }

    def clean_nome(self):
        nome = self.cleaned_data["nome"].strip()
        if not nome:
            raise forms.ValidationError("Informe o nome do ambiente.")
        return nome

    def clean(self):
        data = super().clean()
        campos = [data.get(k) for k in ("planta_x", "planta_y", "planta_largura", "planta_altura")]
        if any(v is not None for v in campos):
            if any(v is None for v in campos):
                raise forms.ValidationError(
                    "Para posicionar na planta, preencha posição X, Y, largura e altura (ou deixe os quatro em branco)."
                )
            x, y, w, h = campos
            if w < 5 or h < 5:
                raise forms.ValidationError("Largura e altura mínimas na planta: 5%.")
            if x + w > 100 or y + h > 100:
                raise forms.ValidationError("O ambiente passa da borda da planta: X + largura e Y + altura devem ser até 100.")
        return data


class CategoriaPersonalizadaForm(forms.ModelForm):
    """Categoria própria do usuário (além das categorias padrão)."""

    class Meta:
        model = CategoriaPersonalizada
        fields = ["nome", "icone", "cor"]
        widgets = {"cor": forms.TextInput(attrs={"type": "color"}), "icone": IconePicker}
        help_texts = {"cor": "Cor do ícone na planta.", "icone": "Escolha o desenho que representa esta categoria na planta."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["icone"].required = False

    def clean_icone(self):
        return self.cleaned_data.get("icone") or icones.ICONE_PADRAO

    def clean_nome(self):
        nome = self.cleaned_data["nome"].strip()
        valor = slugify(nome)
        if not valor:
            raise forms.ValidationError("Use um nome com letras ou números.")
        padrao = Equipamento.Categoria.choices
        if valor in {v for v, _ in padrao} or nome.lower() in {r.lower() for _, r in padrao}:
            raise forms.ValidationError("Já existe uma categoria com esse nome.")
        outras = CategoriaPersonalizada.objects.exclude(pk=self.instance.pk)
        if outras.filter(valor=valor).exists() or outras.filter(nome__iexact=nome).exists():
            raise forms.ValidationError("Já existe uma categoria com esse nome.")
        return nome

    def clean_cor(self):
        cor = self.cleaned_data["cor"].strip()
        if len(cor) != 7 or not cor.startswith("#") or any(c not in "0123456789abcdefABCDEF" for c in cor[1:]):
            raise forms.ValidationError("Escolha uma cor válida.")
        return cor


class EquipamentoForm(forms.ModelForm):
    categoria_outro = forms.CharField(
        label="Qual categoria?", required=False, max_length=40,
        help_text="Digite o nome para criar uma categoria nova (ou usar uma que já existe).",
    )
    categoria_icone = forms.ChoiceField(
        label="Ícone da nova categoria", required=False, choices=icones.CHOICES, widget=IconePicker, initial=icones.ICONE_PADRAO,
    )
    field_order = [
        "patrimonio", "nome", "categoria", "categoria_outro", "categoria_icone", "fabricante", "modelo",
        "numero_serie", "status", "ambiente", "observacoes",
    ]

    class Meta:
        model = Equipamento
        fields = [
            "patrimonio", "nome", "categoria", "fabricante", "modelo",
            "numero_serie", "status", "ambiente", "observacoes",
        ]
        widgets = {"observacoes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # categorias padrão + personalizadas
        self.fields["categoria"] = forms.ChoiceField(
            label="Categoria", choices=[(valor, rotulo) for valor, rotulo, _ in catalogo_categorias()]
        )
        self.order_fields(self.field_order)
        self._criar_categoria = None

    def clean(self):
        dados = super().clean()
        self._criar_categoria = None
        if dados.get("categoria") == Equipamento.Categoria.OUTRO:
            nome = (dados.get("categoria_outro") or "").strip()
            if nome:
                valor = slugify(nome)
                padrao = {r.lower(): v for v, r in Equipamento.Categoria.choices}
                padrao.update({v: v for v, _ in Equipamento.Categoria.choices})
                if not valor:
                    self.add_error("categoria_outro", "Use um nome com letras ou números.")
                elif nome.lower() in padrao or valor in padrao:
                    dados["categoria"] = padrao.get(nome.lower()) or padrao[valor]  # já é uma categoria padrão
                else:
                    existente = (
                        CategoriaPersonalizada.objects.filter(valor=valor).first()
                        or CategoriaPersonalizada.objects.filter(nome__iexact=nome).first()
                    )
                    if existente:
                        dados["categoria"] = existente.valor
                    else:
                        self._criar_categoria = (nome, valor)
                        dados["categoria"] = valor
        return dados

    def save(self, commit=True):
        if self._criar_categoria:
            nome, valor = self._criar_categoria
            icone = self.cleaned_data.get("categoria_icone") or icones.ICONE_PADRAO
            CategoriaPersonalizada.objects.get_or_create(
                valor=valor, defaults={"nome": nome, "cor": proxima_cor_categoria(), "icone": icone}
            )
        return super().save(commit)

    def clean_patrimonio(self):
        patrimonio = self.cleaned_data["patrimonio"].strip().upper()
        if not patrimonio:
            raise forms.ValidationError("Informe a identificação/patrimônio.")
        return patrimonio


class ManutencaoForm(forms.ModelForm):
    """US08 — data, problema, ação executada e observação."""

    class Meta:
        model = Manutencao
        fields = ["data", "problema", "acao", "observacao"]
        widgets = {
            "data": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "problema": forms.Textarea(attrs={"rows": 3}),
            "acao": forms.Textarea(attrs={"rows": 3}),
            "observacao": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound:
            self.fields["data"].initial = timezone.localdate

    def clean_data(self):
        data = self.cleaned_data["data"]
        if data > timezone.localdate():
            raise forms.ValidationError("A data da manutenção não pode estar no futuro.")
        return data

    def clean_problema(self):
        texto = self.cleaned_data["problema"].strip()
        if not texto:
            raise forms.ValidationError("Descreva o problema.")
        return texto

    def clean_acao(self):
        texto = self.cleaned_data["acao"].strip()
        if not texto:
            raise forms.ValidationError("Informe a ação executada.")
        return texto


class MovimentacaoForm(forms.Form):
    """US09 — escolher o novo ambiente (o atual não é oferecido) e, se for o caso, o novo status."""

    destino = forms.ModelChoiceField(queryset=Ambiente.objects.all(), label="Novo ambiente", empty_label="Selecione…")
    status = forms.ChoiceField(label="Status do equipamento", required=False)
    observacao = forms.CharField(label="Observação", required=False, widget=forms.Textarea(attrs={"rows": 2}))

    def __init__(self, *args, equipamento, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["destino"].queryset = Ambiente.objects.exclude(pk=equipamento.ambiente_id)
        opcoes = [(v, r) for v, r in Equipamento.Status.choices if v != Equipamento.Status.INATIVO]
        self.fields["status"].choices = [("", "Manter o status atual")] + opcoes


class ChamadoForm(forms.ModelForm):
    """Abertura de chamado de manutenção."""

    class Meta:
        model = Chamado
        fields = ["descricao", "prioridade"]
        widgets = {"descricao": forms.Textarea(attrs={"rows": 4})}

    def clean_descricao(self):
        texto = self.cleaned_data["descricao"].strip()
        if not texto:
            raise forms.ValidationError("Descreva o problema.")
        return texto


class ConcluirChamadoForm(forms.Form):
    resolucao = forms.CharField(label="O que foi feito para resolver", widget=forms.Textarea(attrs={"rows": 3}))

    def clean_resolucao(self):
        texto = self.cleaned_data["resolucao"].strip()
        if not texto:
            raise forms.ValidationError("Descreva a resolução para concluir o chamado.")
        return texto


class PlantaFundoForm(forms.Form):
    """Imagem da planta real do local (PNG, JPG ou WebP, até 8 MB)."""

    EXTENSOES = (".png", ".jpg", ".jpeg", ".webp")
    LIMITE = 8 * 1024 * 1024

    imagem = forms.FileField(label="Imagem da planta", help_text="PNG, JPG ou WebP, até 8 MB. Se a planta estiver em PDF ou CAD, exporte como imagem.")

    def clean_imagem(self):
        arquivo = self.cleaned_data["imagem"]
        nome = arquivo.name.lower()
        if not nome.endswith(self.EXTENSOES):
            raise forms.ValidationError("Use um arquivo PNG, JPG ou WebP.")
        if arquivo.size > self.LIMITE:
            raise forms.ValidationError("A imagem passa de 8 MB. Reduza o tamanho e envie de novo.")
        inicio = arquivo.read(12)
        arquivo.seek(0)
        png = inicio.startswith(b"\x89PNG\r\n\x1a\n")
        jpg = inicio.startswith(b"\xff\xd8\xff")
        webp = inicio[:4] == b"RIFF" and inicio[8:12] == b"WEBP"
        if not (png or jpg or webp):
            raise forms.ValidationError("O arquivo não parece ser uma imagem PNG, JPG ou WebP válida.")
        return arquivo


class RetirarEstoqueForm(forms.Form):
    """Tirar um equipamento do estoque: escolher para qual ambiente ele vai."""

    destino = forms.ModelChoiceField(queryset=Ambiente.objects.all(), label="Vai para qual ambiente?", empty_label="Selecione…")
    observacao = forms.CharField(label="Observação", required=False, widget=forms.Textarea(attrs={"rows": 2}))

    def __init__(self, *args, equipamento, **kwargs):
        super().__init__(*args, **kwargs)
        estoque = Ambiente.do_estoque()
        qs = Ambiente.objects.all()
        if estoque:
            qs = qs.exclude(pk=estoque.pk)  # o ambiente do estoque é justamente de onde ele está saindo
        self.fields["destino"].queryset = qs
