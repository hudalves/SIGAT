"""Dados fictícios para demonstrar a planta do cartório (nenhum dado real).

A planta (static/inventario/demo/planta_cartorio.svg) segue o desenho original do cartório. Os ambientes abaixo são as
áreas clicáveis em cima dela, em % da largura/altura da planta. A posição dos equipamentos é dada em pixels da planta
(428 x 558) e convertida para % do ambiente na hora de gravar.
"""

PLANTA_LARGURA, PLANTA_ALTURA = 428, 558

# nome, tipo, x, y, largura, altura (em % da planta)
AMBIENTES = [
    ("Escrituras", "setor", 3, 2, 94, 20),
    ("Sala do CEO", "sala", 3, 15, 19, 7),
    ("Administrativo", "setor", 3, 22, 13, 23),
    ("Área de serviço", "outro", 3, 45, 13, 24),
    ("Lavabo 1", "outro", 3, 69, 7, 7),
    ("Lavabo 2", "outro", 10, 69, 6, 7),
    ("Firmas", "atendimento", 16, 22, 25, 40),
    ("Lobby", "atendimento", 41, 22, 40, 19),
    ("Recepção", "atendimento", 41, 41, 17, 21),
    ("Sala de reunião", "sala", 81, 22, 16, 10),
    ("Sala de servidores", "sala", 81, 32, 16, 9),
    ("Registro civil", "atendimento", 58, 41, 39, 21),
    ("Corredor", "outro", 41, 62, 9, 14),
    ("Arquivo", "deposito", 50, 62, 47, 14),
    ("Sala de TI", "sala", 50, 76, 47, 22),
]

# ambiente onde ficam os equipamentos em estoque
AMBIENTE_ESTOQUE = "Sala de TI"


def posicao_no_ambiente(nome_ambiente, px, py):
    """Converte um ponto da planta (em pixels) para % da caixa do ambiente."""
    _, _, x, y, w, h = next(a for a in AMBIENTES if a[0] == nome_ambiente)
    rx = (px / PLANTA_LARGURA * 100 - x) / w * 100
    ry = (py / PLANTA_ALTURA * 100 - y) / h * 100
    return round(min(97, max(3, rx)), 1), round(min(97, max(3, ry)), 1)


CATEGORIA_EXTRA = ("Servidor", "#e11d48")

# valor, nome, cor, ícone (categorias que o cartório criou além das padrão)
CATEGORIAS_EXTRA = [
    ("servidor", "Servidor", "#e11d48", "servidor"),
    ("biometria", "Leitor biométrico", "#0d9488", "biometria"),
    ("scanner", "Scanner", "#7c3aed", "scanner"),
    ("nobreak", "Nobreak", "#d97706", "nobreak"),
]

# patrimônio, nome, categoria, fabricante, modelo, ambiente, x, y (px da planta), status
EQUIPAMENTOS = [
    ("DEMO-101", "PC Escrituras 1", "computador", "Dell", "OptiPlex 3080", "Escrituras", 40, 41, "em_uso"),
    ("DEMO-102", "PC Escrituras 2", "computador", "Dell", "OptiPlex 3080", "Escrituras", 110, 41, "em_uso"),
    ("DEMO-103", "Monitor Escrituras 1", "monitor", "LG", "24MK430H", "Escrituras", 165, 41, "em_uso"),
    ("DEMO-104", "PC Escrituras 3", "computador", "HP", "ProDesk 400", "Escrituras", 230, 41, "manutencao"),
    ("DEMO-105", "Impressora Escrituras", "impressora", "Brother", "HL-L5102", "Escrituras", 295, 22, "em_uso"),
    ("DEMO-111", "PC CEO", "computador", "Lenovo", "ThinkCentre M70", "Sala do CEO", 24, 115, "em_uso"),
    ("DEMO-112", "Monitor CEO", "monitor", "Dell", "P2422H", "Sala do CEO", 41, 100, "em_uso"),
    ("DEMO-121", "PC Administrativo 1", "computador", "Dell", "OptiPlex 3080", "Administrativo", 63, 141, "em_uso"),
    ("DEMO-122", "PC Administrativo 2", "computador", "Dell", "OptiPlex 3080", "Administrativo", 63, 166, "em_uso"),
    ("DEMO-123", "Impressora Administrativo", "impressora", "HP", "LaserJet M428", "Administrativo", 20, 166, "em_uso"),
    ("DEMO-141", "PC Firmas 1", "computador", "Dell", "OptiPlex 3080", "Firmas", 166, 168, "em_uso"),
    ("DEMO-142", "PC Firmas 2", "computador", "Dell", "OptiPlex 3080", "Firmas", 166, 195, "em_uso"),
    ("DEMO-143", "Leitor biométrico", "biometria", "Suprema", "BioMini", "Firmas", 102, 133, "em_uso"),
    ("DEMO-144", "Impressora Firmas 1", "impressora", "HP", "LaserJet Pro M404", "Firmas", 107, 244, "em_uso"),
    ("DEMO-145", "Impressora Firmas 2", "impressora", "Brother", "HL-L5102", "Firmas", 107, 263, "em_uso"),
    ("DEMO-146", "Impressora Firmas 3", "impressora", "Epson", "L3250", "Firmas", 107, 282, "em_uso"),
    ("DEMO-151", "Roteador Wi-Fi Lobby", "rede", "TP-Link", "Archer C6", "Lobby", 292, 136, "em_uso"),
    ("DEMO-152", "Totem de senha", "periferico", "Elgin", "i9", "Lobby", 202, 176, "em_uso"),
    ("DEMO-161", "PC Recepção", "computador", "HP", "ProDesk 400", "Recepção", 201, 316, "em_uso"),
    ("DEMO-162", "Monitor Recepção", "monitor", "LG", "24MK430H", "Recepção", 217, 316, "em_uso"),
    ("DEMO-171", "PC Registro civil 1", "computador", "Dell", "OptiPlex 3080", "Registro civil", 258, 268, "em_uso"),
    ("DEMO-172", "PC Registro civil 2", "computador", "Dell", "OptiPlex 3080", "Registro civil", 258, 301, "em_uso"),
    ("DEMO-181", "Servidor de arquivos", "servidor", "Dell", "PowerEdge T150", "Sala de servidores", 404, 198, "em_uso"),
    ("DEMO-182", "Switch principal", "rede", "TP-Link", "TL-SG1024", "Sala de servidores", 404, 216, "em_uso"),
    ("DEMO-191", "Bancada de testes", "computador", "Dell", "OptiPlex 3040", "Sala de TI", 262, 441, "estoque"),
    ("DEMO-130", "Notebook reserva", "notebook", "Lenovo", "ThinkPad E14", "Sala de TI", 330, 441, "estoque"),
    ("DEMO-192", "Nobreak", "nobreak", "SMS", "Manager III", "Sala de TI", 405, 504, "em_uso"),
]

# patrimônio, descrição, prioridade, iniciar?
CHAMADOS = [
    ("DEMO-104", "Computador reinicia sozinho durante a lavratura de escrituras.", "alta", True),
    ("DEMO-130", "Bateria não carrega (dado fictício).", "media", False),
    ("DEMO-151", "Sinal Wi-Fi fraco no lobby (dado fictício).", "baixa", False),
]
