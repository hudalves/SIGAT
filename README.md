# SIGAT — Sistema de Gestão de Ativos de TI

![Testes](https://github.com/hudalves/SIGAT/actions/workflows/tests.yml/badge.svg)

MVP em Django (Projeto M2 — Métodos Ágeis). Este pacote cobre a **Sprint 1**: US01 a US04
(ambientes, cadastro, consulta/busca, edição e inativação de equipamentos).

## Atalho (automático)

- Windows: dê dois cliques em `1_local_e_github.bat` (cria o ambiente, migra, testa e envia ao GitHub).
- Mac/Linux: `./1_local_e_github.sh`
- PythonAnywhere (console Bash, depois de criar o web app na aba Web): `bash 2_deploy_pythonanywhere.sh`
- Dados fictícios de demonstração: `python manage.py seed_demo`

## Como rodar (manual)

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py makemigrations inventario
python manage.py migrate
python manage.py createsuperuser  # opcional, para usar /admin/
python manage.py runserver
```

Acesse http://127.0.0.1:8000/

## Testes

```bash
python manage.py test
```

## Mapa das histórias

| História | Onde está |
|---|---|
| US01 Ambientes | `/ambientes/`, `/ambientes/novo/` |
| US02 Cadastro de equipamento | `/equipamentos/novo/` |
| US03 Consulta e busca | `/equipamentos/` (busca por patrimônio, nome/modelo, categoria) |
| Planta 2D interativa | `/planta/` — arraste ambientes e equipamentos (Modo edição), clique para ver detalhes, busca e filtro por categoria; mover um item para outro ambiente atualiza a localização |
| US08 Histórico de manutenção | ficha do equipamento → "Registrar manutenção"; histórico na própria ficha |
| US09 Movimentação | arrastar o equipamento na planta (pede confirmação) ou trocar o ambiente na edição; "Enviar para o estoque" leva o item para a Sala de TI e "Retirar do estoque" pergunta para qual ambiente ele vai |
| US10 Exportar CSV | botão "Exportar CSV" em `/equipamentos/` (respeita busca, categoria e inativos); abre direto no Excel |
| US04 Editar / inativar | `/equipamentos/<id>/editar/`, `/equipamentos/<id>/inativar/` |

Próximas Sprints: planta interativa (US05–US07), manutenção, movimentação e CSV (US08–US10).

## Integração Contínua

A cada `push` e pull request, o GitHub Actions (`.github/workflows/tests.yml`) instala as dependências,
confere se as migrações foram commitadas e roda todos os testes. O resultado aparece na aba **Actions**
do repositório e no selo no topo deste arquivo.

## Acesso e perfis

Todas as telas exigem login (`/login/`). **Não há cadastro público:** as contas são criadas pelo administrador em
**Usuários → Novo usuário**. Cada pessoa pode trocar a própria senha em **Alterar senha**.

| Perfil | O que pode |
|---|---|
| Administrador | Tudo: o que o técnico faz, mais **criar, editar e excluir ambientes** (exclusivo do administrador), **excluir categorias**, gerenciar usuários e trocar a imagem da planta |
| Técnico | Mexer na planta (Modo edição), cadastrar/editar/**excluir equipamentos**, criar e editar categorias, mover equipamentos na planta (não mexe nos ambientes), mandar para o estoque, exportar CSV, atender chamados e **ver o histórico de manutenção, de movimentação e a ação executada** |
| Usuário | Só **visualiza** a planta e os equipamentos e **abre chamados**; acompanha apenas os chamados que ele mesmo abriu ("Meus chamados"). Não vê o histórico, a ação executada, ambientes, categorias nem o CSV |

O primeiro administrador é criado com `python manage.py createsuperuser`. Depois, ele cria os demais usuários,
altera perfis e desativa contas em **Usuários**.

## Chamados de manutenção

O usuário solicita a manutenção abrindo um chamado na ficha do equipamento (só descreve o problema e a prioridade).
O técnico (ou o administrador) inicia o atendimento (o equipamento passa para **Em manutenção**) e conclui informando a
ação executada, que entra no histórico de manutenção (visível só para técnico e administrador); ao concluir ou cancelar, o status anterior é restaurado.

## Histórico de movimentação

Registra mudanças de ambiente **e de status**: o equipamento entrar em manutenção (por chamado, pela edição ou ao mover),
sair dela, ou ser inativado. Cada registro mostra o evento, a origem, o destino, a troca de status, a observação e quem fez.

## Categorias

Além das categorias padrão, ao escolher **Outro** no cadastro do equipamento aparece a caixa **Qual categoria?**;
o nome digitado vira uma categoria nova (com cor automática) ou reaproveita uma que já existe. A página **Categorias**
lista todas, e o administrador pode excluir as personalizadas que nenhum equipamento usa.

## Planta com imagem real

O administrador envia a planta do local (PNG, JPG, WebP, até 8 MB; o exemplo do cartório é um desenho vetorial SVG instalado pelo comando abaixo) em **Planta → Imagem de fundo**. O quadro assume a
proporção da imagem e, no **Modo edição**, ambientes e equipamentos são arrastados para cima dela. A imagem fica na pasta
`media/` e só é entregue a usuários logados.

## Planta de exemplo do cartório (demonstração)

```
python manage.py seed_cartorio_demo --imagem
```
A opção `--imagem` instala o desenho da planta (paredes, pisos, portas, balcões de atendimento, mesas, cadeiras e computadores)
como imagem de fundo. Os ambientes ficam como zonas clicáveis sobre o desenho e cada categoria de equipamento tem seu ícone
(escolhido ao criar a categoria). A Sala de TI é o ambiente de estoque. Rodar de novo também reposiciona os itens de exemplo.

O desenho é gerado por `tools/gen_planta.py` (paredes, guichês, mesas, cadeiras, impressoras, pilar e portas em coordenadas da planta).
Para ajustar o desenho e instalar de novo:
```
python tools/gen_planta.py inventario/static/inventario/demo/planta_cartorio.svg
python manage.py collectstatic --noinput
python manage.py seed_cartorio_demo --imagem
``` Carrega 15 ambientes, 25 equipamentos e 3 chamados fictícios sobre a planta de exemplo (idempotente).
