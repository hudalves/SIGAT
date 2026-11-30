"""Dados fictícios para demonstrar a planta do cartório (nenhum dado real)."""

# nome, tipo, x, y, largura, altura (em % da imagem da planta)
AMBIENTES = [
    ("Sala do CEO", "sala", 0, 0, 16, 26),
    ("Escrituras", "setor", 16, 0, 50, 26),
    ("Sala de reunião", "sala", 66, 0, 18, 26),
    ("Sala de servidores", "sala", 84, 0, 16, 26),
    ("Administrativo", "setor", 0, 26, 16, 44),
    ("Firmas", "atendimento", 16, 26, 26, 44),
    ("Lobby", "atendimento", 42, 26, 30, 26),
    ("Recepção", "atendimento", 42, 52, 30, 18),
    ("Registro civil", "atendimento", 72, 26, 28, 44),
    ("Área de serviço", "outro", 0, 70, 16, 30),
    ("Lavabo 1", "outro", 16, 70, 10, 15),
    ("Lavabo 2", "outro", 16, 85, 10, 15),
    ("Corredor", "outro", 26, 70, 8, 30),
    ("Arquivo", "deposito", 34, 70, 30, 30),
    ("Sala de TI", "sala", 64, 70, 36, 30),
]

# ambiente onde ficam os equipamentos em estoque
AMBIENTE_ESTOQUE = "Sala de TI"

CATEGORIA_EXTRA = ("Servidor", "#e11d48")

# patrimônio, nome, categoria, fabricante, modelo, ambiente, x, y, status
EQUIPAMENTOS = [
    ("DEMO-101", "PC Escrituras 1", "computador", "Dell", "OptiPlex 3080", "Escrituras", 12, 40, "em_uso"),
    ("DEMO-102", "PC Escrituras 2", "computador", "Dell", "OptiPlex 3080", "Escrituras", 32, 40, "em_uso"),
    ("DEMO-103", "Monitor Escrituras 1", "monitor", "LG", "24MK430H", "Escrituras", 12, 72, "em_uso"),
    ("DEMO-104", "PC Escrituras 3", "computador", "HP", "ProDesk 400", "Escrituras", 55, 40, "manutencao"),
    ("DEMO-105", "Impressora Escrituras", "impressora", "Brother", "HL-L5102", "Escrituras", 85, 50, "em_uso"),
    ("DEMO-111", "PC CEO", "computador", "Lenovo", "ThinkCentre M70", "Sala do CEO", 40, 50, "em_uso"),
    ("DEMO-112", "Monitor CEO", "monitor", "Dell", "P2422H", "Sala do CEO", 70, 50, "em_uso"),
    ("DEMO-121", "PC Administrativo 1", "computador", "Dell", "OptiPlex 3080", "Administrativo", 35, 25, "em_uso"),
    ("DEMO-122", "PC Administrativo 2", "computador", "Dell", "OptiPlex 3080", "Administrativo", 35, 60, "em_uso"),
    ("DEMO-123", "Impressora Administrativo", "impressora", "HP", "LaserJet M428", "Administrativo", 70, 80, "em_uso"),
    ("DEMO-130", "Notebook reserva", "notebook", "Lenovo", "ThinkPad E14", "Sala de TI", 50, 78, "estoque"),
    ("DEMO-141", "PC Firmas 1", "computador", "Dell", "OptiPlex 3080", "Firmas", 25, 25, "em_uso"),
    ("DEMO-142", "PC Firmas 2", "computador", "Dell", "OptiPlex 3080", "Firmas", 65, 25, "em_uso"),
    ("DEMO-143", "Leitor biométrico", "periferico", "Suprema", "BioMini", "Firmas", 25, 60, "em_uso"),
    ("DEMO-144", "Scanner de documentos", "impressora", "Fujitsu", "fi-7160", "Firmas", 65, 65, "em_uso"),
    ("DEMO-151", "Roteador Wi-Fi Lobby", "rede", "TP-Link", "Archer C6", "Lobby", 50, 50, "em_uso"),
    ("DEMO-152", "Totem de senha", "periferico", "Elgin", "i9", "Lobby", 20, 50, "em_uso"),
    ("DEMO-161", "PC Recepção", "computador", "HP", "ProDesk 400", "Recepção", 35, 40, "em_uso"),
    ("DEMO-162", "Monitor Recepção", "monitor", "LG", "24MK430H", "Recepção", 70, 40, "em_uso"),
    ("DEMO-171", "PC Registro civil 1", "computador", "Dell", "OptiPlex 3080", "Registro civil", 25, 35, "em_uso"),
    ("DEMO-172", "PC Registro civil 2", "computador", "Dell", "OptiPlex 3080", "Registro civil", 65, 35, "em_uso"),
    ("DEMO-181", "Servidor de arquivos", "servidor", "Dell", "PowerEdge T150", "Sala de servidores", 30, 50, "em_uso"),
    ("DEMO-182", "Switch principal", "rede", "TP-Link", "TL-SG1024", "Sala de servidores", 70, 50, "em_uso"),
    ("DEMO-191", "Bancada de testes", "computador", "Dell", "OptiPlex 3040", "Sala de TI", 25, 45, "estoque"),
    ("DEMO-192", "Nobreak", "periferico", "SMS", "Manager III", "Sala de TI", 75, 45, "em_uso"),
]

# patrimônio, descrição, prioridade, iniciar?
CHAMADOS = [
    ("DEMO-104", "Computador reinicia sozinho durante a lavratura de escrituras.", "alta", True),
    ("DEMO-130", "Bateria não carrega (dado fictício).", "media", False),
    ("DEMO-151", "Sinal Wi-Fi fraco no lobby (dado fictício).", "baixa", False),
]
