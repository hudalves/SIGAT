"""Ícones das categorias de equipamentos (desenhos simples, vista 24x24). Usados na planta, nos filtros e ao criar categorias."""
from django.utils.html import format_html
from django.utils.safestring import mark_safe

# chave: (rótulo, traços do desenho)
ICONES = {
    "computador": ("Computador", '<rect x="6" y="2.5" width="12" height="19" rx="2"/><path d="M9 7h6M12 17.5h.01"/>'),
    "notebook": ("Notebook", '<rect x="5" y="5" width="14" height="10" rx="1.5"/><path d="M2.5 19h19"/>'),
    "monitor": ("Monitor", '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 21h8M12 16v5"/>'),
    "teclado": ("Teclado", '<rect x="2" y="7" width="20" height="10" rx="2"/><path d="M6 11h.01M10 11h.01M14 11h.01M18 11h.01M7 14h10"/>'),
    "periferico": ("Mouse", '<rect x="7" y="3" width="10" height="18" rx="5"/><path d="M12 3v6"/>'),
    "impressora": ("Impressora", '<path d="M7 9V3h10v6M7 17H5a2 2 0 0 1-2-2v-4a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2h-2"/><rect x="7" y="14" width="10" height="7"/>'),
    "scanner": ("Scanner", '<rect x="3" y="13" width="18" height="7" rx="1.5"/><path d="M5 13l2-7h10l2 7M7 16.5h.01"/>'),
    "rede": ("Roteador", '<rect x="3" y="14" width="18" height="6" rx="2"/><path d="M7 17h.01M11 17h.01M8.5 10.5a5 5 0 0 1 7 0M6 8a8.5 8.5 0 0 1 12 0"/>'),
    "wifi": ("Wi-Fi / antena", '<path d="M5 12a10 10 0 0 1 14 0M8 15a6 6 0 0 1 8 0"/><circle cx="12" cy="18.2" r="1.3"/>'),
    "servidor": ("Servidor", '<rect x="3" y="3" width="18" height="7" rx="1.5"/><rect x="3" y="14" width="18" height="7" rx="1.5"/><path d="M7 6.5h.01M7 17.5h.01"/>'),
    "hd": ("HD / backup", '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="12" cy="12" r="3.5"/><path d="M17.5 16h.01"/>'),
    "nobreak": ("Nobreak / energia", '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M13 7l-3 5h4l-3 5"/>'),
    "celular": ("Celular", '<rect x="7" y="2.5" width="10" height="19" rx="2"/><path d="M11 18.5h2"/>'),
    "tablet": ("Tablet", '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M11 18h2"/>'),
    "telefone": ("Telefone", '<path d="M5 4l3-1 2 5-2.5 1.5a11 11 0 0 0 5.5 5.5L15 12.5l5 2-1 3a2 2 0 0 1-2 1.5C9.5 19 5 14.5 4.5 7A2 2 0 0 1 5 4z"/>'),
    "camera": ("Câmera", '<path d="M3 8h4l2-3h6l2 3h4v11H3z"/><circle cx="12" cy="13" r="3.5"/>'),
    "projetor": ("Projetor", '<rect x="2" y="8" width="20" height="9" rx="2"/><circle cx="15" cy="12.5" r="2.5"/><path d="M6 12.5h4M5 20h2M17 20h2"/>'),
    "fone": ("Fone / headset", '<path d="M4 15v-3a8 8 0 0 1 16 0v3"/><rect x="3" y="14" width="4" height="6" rx="1.5"/><rect x="17" y="14" width="4" height="6" rx="1.5"/>'),
    "biometria": ("Leitor biométrico", '<path d="M5 12a7 7 0 0 1 14 0M8 12a4 4 0 0 1 8 0M12 12v6M9 16v1.5M15 15v2.5"/>'),
    "relogio": ("Relógio de ponto", '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>'),
    "cabo": ("Cabo / conector", '<path d="M8 3v5M16 3v5M6 8h12v4a6 6 0 0 1-12 0zM12 18v3"/>'),
    "etiqueta": ("Etiqueta", '<path d="M3 12V4h8l9 9-8 8z"/><circle cx="7.5" cy="8.5" r="1"/>'),
    "caixa": ("Outro (caixa)", '<path d="M21 8l-9-5-9 5v8l9 5 9-5zM3 8l9 5 9-5M12 13v8"/>'),
}

ICONE_PADRAO = "caixa"
# categorias padrão do sistema -> ícone
ICONE_DAS_CATEGORIAS_PADRAO = {
    "computador": "computador", "notebook": "notebook", "monitor": "monitor", "impressora": "impressora",
    "rede": "rede", "periferico": "periferico", "outro": "caixa",
}
CHOICES = [(k, v[0]) for k, v in ICONES.items()]


def svg(chave, classe=""):
    """Ícone pronto para colocar no HTML (usa a cor do texto atual)."""
    tracos = ICONES.get(chave, ICONES[ICONE_PADRAO])[1]
    return mark_safe(
        f'<svg class="{classe}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{tracos}</svg>'
    )


def tracos_json():
    return {k: v[1] for k, v in ICONES.items()}
