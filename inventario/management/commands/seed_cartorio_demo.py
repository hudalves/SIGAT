from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files import File
from django.core.management.base import BaseCommand

from inventario import dados_exemplo as d
from inventario.models import Ambiente, CategoriaPersonalizada, Chamado, Equipamento, PlantaFundo

IMAGEM_PADRAO = Path(__file__).resolve().parents[2] / "static" / "inventario" / "demo" / "planta_cartorio.svg"


class Command(BaseCommand):
    help = "Carrega a planta de exemplo do cartório (ambientes, equipamentos e chamados fictícios)."

    def add_arguments(self, parser):
        parser.add_argument("--imagem", action="store_true", help="Também usa o desenho da planta do cartório como imagem de fundo (substitui a atual).")

    def handle(self, *args, **opts):
        for valor, nome, cor, icone in d.CATEGORIAS_EXTRA:
            CategoriaPersonalizada.objects.get_or_create(valor=valor, defaults={"nome": nome, "cor": cor, "icone": icone})
        amb = {}
        for nome, tipo, x, y, w, h in d.AMBIENTES:
            a, _ = Ambiente.objects.get_or_create(nome=nome, defaults={"tipo": tipo})
            a.planta_x, a.planta_y, a.planta_largura, a.planta_altura = x, y, w, h
            a.tipo = tipo
            a.e_estoque = nome == d.AMBIENTE_ESTOQUE
            a.save()
            amb[nome] = a
        novos = 0
        for pat, nome, cat, fab, mod, ambiente, px, py, status in d.EQUIPAMENTOS:
            x, y = d.posicao_no_ambiente(ambiente, px, py)
            eq, criado = Equipamento.objects.get_or_create(patrimonio=pat, defaults=dict(
                nome=nome, categoria=cat, fabricante=fab, modelo=mod, numero_serie="SN-" + pat,
                status="em_uso" if status == "manutencao" else status, ambiente=amb[ambiente], planta_x=x, planta_y=y))
            novos += int(criado)
            if not criado:  # rodar de novo atualiza só o lugar na planta (não mexe no status)
                eq.ambiente, eq.planta_x, eq.planta_y, eq.categoria = amb[ambiente], x, y, cat
                eq.save(update_fields=["ambiente", "planta_x", "planta_y", "categoria"])
        usuario = get_user_model().objects.filter(is_superuser=True).first()
        for pat, texto, prio, iniciar in d.CHAMADOS:
            eq = Equipamento.objects.get(patrimonio=pat)
            if eq.chamados.exists():
                continue
            c = Chamado.objects.create(equipamento=eq, descricao=texto, prioridade=prio, aberto_por=usuario)
            if iniciar:
                c.iniciar(usuario)
        if opts["imagem"] and IMAGEM_PADRAO.exists():
            for antigo in PlantaFundo.objects.all():  # a planta de exemplo substitui a imagem anterior
                antigo.imagem.delete(save=False)
                antigo.delete()
            fundo = PlantaFundo()
            with IMAGEM_PADRAO.open("rb") as f:
                fundo.imagem.save("planta_cartorio.svg", File(f), save=True)
        self.stdout.write(self.style.SUCCESS(f"Planta de exemplo carregada: {len(amb)} ambientes, {novos} equipamentos novos."))
