(function () {
  "use strict";
  var plan = document.getElementById("planta");
  if (!plan) return;

  var dados = JSON.parse(document.getElementById("planta-dados").textContent);
  var csrf = document.querySelector("[name=csrfmiddlewaretoken]").value;
  var statusEl = document.getElementById("planta-status");
  var contagemEl = document.getElementById("contagem");
  var painel = document.getElementById("painel");
  var editToggle = document.getElementById("modo-edicao");
  var dica = document.getElementById("dica-edicao");
  var busca = document.getElementById("busca");
  var legenda = document.getElementById("legenda");
  var wrap = document.getElementById("planta-wrap");
  var cartao = document.getElementById("cartao-planta");
  var rotulosToggle = document.getElementById("rotulos");
  var iconesToggle = document.getElementById("icones");
  var zoomMais = document.getElementById("zoom-mais");
  var zoomMenos = document.getElementById("zoom-menos");
  var zoomReset = document.getElementById("zoom-reset");
  var telaCheia = document.getElementById("tela-cheia");
  var zoom = 1;
  var areasToggle = document.getElementById("areas");
  var calorToggle = document.getElementById("calor");
  var abas = document.querySelectorAll(".abas button");
  var aba = "amb";
  var proporcao = 29 / 20, proporcaoRef = 0;
  var tip = null;

  var AMB = dados.ambientes;
  var EQ = dados.equipamentos;
  var editando = false;
  var ocultas = {};
  var selecionado = null; // {tipo: "eq" | "amb", id: n}
  var suprimirClick = false;

  // Ícones das categorias: os desenhos e a ligação categoria -> ícone vêm do servidor.
  function icone(cat) {
    var chave = (dados.icone_categoria || {})[cat] || "caixa";
    var tracos = (dados.icones || {})[chave] || (dados.icones || {}).caixa || "";
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + tracos + "</svg>";
  }

  function el(tag, cls, texto) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (texto !== undefined && texto !== null) e.textContent = texto;
    return e;
  }
  function clamp(v, a, b) { return Math.min(b, Math.max(a, v)); }
  function ambPorId(id) { return AMB.filter(function (a) { return a.id === id; })[0]; }
  function eqPorId(id) { return EQ.filter(function (e) { return e.id === id; })[0]; }
  function urlDe(chave, id) { return dados.urls[chave].replace("/0/", "/" + id + "/"); }
  function setStatus(msg, erro) { statusEl.textContent = msg; statusEl.className = "status" + (erro ? " erro" : ""); }
  function evitarClickFantasma() {
    suprimirClick = true;
    setTimeout(function () { suprimirClick = false; }, 0);
  }

  function post(url, corpo) {
    setStatus("Salvando…");
    return fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
      body: JSON.stringify(corpo)
    }).then(function (r) {
      if (!r.ok) throw new Error("http " + r.status);
      return r.json();
    }).then(function (j) {
      setStatus("Salvo ✓");
      return j;
    }).catch(function (err) {
      setStatus("Erro ao salvar. Recarregue a página.", true);
      throw err;
    });
  }

  function selecionar(s) { selecionado = s; aba = "det"; render(); }

  function mostrarTip(e, mk) {
    esconderTip();
    tip = el("div", "dica-tooltip");
    tip.appendChild(el("strong", null, e.patrimonio + " — " + (e.nome || e.modelo)));
    tip.appendChild(el("span", null, e.categoria_label + " · " + e.status_label + (e.chamados_abertos ? " · " + e.chamados_abertos + " chamado(s)" : "")));
    document.body.appendChild(tip);
    var r = mk.getBoundingClientRect();
    tip.style.left = Math.min(window.innerWidth - 250, Math.max(8, r.left + r.width / 2 - 100)) + "px";
    tip.style.top = (r.top - tip.offsetHeight - 8 < 8 ? r.bottom + 8 : r.top - tip.offsetHeight - 8) + "px";
  }
  function esconderTip() { if (tip) { tip.remove(); tip = null; } }

  // ---------- marcadores (equipamentos)
  function criarMarcador(e) {
    var mk = el("i", "mk sts-" + e.status);
    mk.style.background = e.categoria_cor || "#757575";
    mk.innerHTML = icone(e.categoria);
    mk.dataset.rot = e.patrimonio;
    mk.dataset.id = e.id;
    mk.title = e.patrimonio + " — " + (e.nome || e.modelo);
    if (selecionado && selecionado.tipo === "eq" && selecionado.id === e.id) mk.classList.add("sel");
    mk.addEventListener("pointerenter", function (ev) { if (ev.pointerType !== "touch") mostrarTip(e, mk); });
    mk.addEventListener("pointerleave", esconderTip);
    mk.addEventListener("pointerdown", function (ev) {
      ev.stopPropagation();
      if (editando) arrastarMarcador(mk, e, ev);
    });
    mk.addEventListener("click", function (ev) {
      ev.stopPropagation();
      if (suprimirClick) return;
      selecionar({ tipo: "eq", id: e.id });
    });
    return mk;
  }

  function arrastarMarcador(mk, e, ev) {
    ev.preventDefault();
    mk.setPointerCapture(ev.pointerId);
    var moveu = false;

    function mover(m) {
      if (!moveu && Math.abs(m.clientX - ev.clientX) + Math.abs(m.clientY - ev.clientY) < 4) return;
      moveu = true;
      mk.classList.add("arrastando");
      mk.style.left = m.clientX + "px";
      mk.style.top = m.clientY + "px";
    }

    function soltar(u) {
      mk.removeEventListener("pointermove", mover);
      mk.removeEventListener("pointerup", soltar);
      if (!moveu) return;
      evitarClickFantasma();
      var alvo = document.elementsFromPoint(u.clientX, u.clientY).filter(function (n) {
        return n.classList && n.classList.contains("sala");
      })[0];
      if (!alvo) { render(); setStatus("Solte o equipamento dentro de um ambiente."); return; }
      var amb = ambPorId(parseInt(alvo.dataset.id, 10));
      var r = alvo.getBoundingClientRect();
      var x = clamp(Math.round((u.clientX - r.left) / r.width * 1000) / 10, 3, 97);
      var y = clamp(Math.round((u.clientY - r.top) / r.height * 1000) / 10, 3, 97);
      var mudouAmbiente = amb.id !== e.ambiente;
      if (mudouAmbiente && !confirm("Mover " + e.patrimonio + " para " + amb.nome + "? Isso atualiza a localização no inventário.")) {
        render();
        return;
      }
      var corpo = { x: x, y: y };
      if (mudouAmbiente) corpo.ambiente = amb.id;
      post(urlDe("equipamento", e.id), corpo).then(function () {
        e.x = x; e.y = y; e.ambiente = amb.id;
        render();
      }).catch(function () { render(); });
    }

    mk.addEventListener("pointermove", mover);
    mk.addEventListener("pointerup", soltar);
  }

  // ---------- ambientes
  function ligarSala(sala, a) {
    sala.addEventListener("click", function () {
      if (suprimirClick) return;
      selecionar({ tipo: "amb", id: a.id });
    });

    sala.addEventListener("pointerdown", function (ev) {
      if (!editando || !dados.pode_editar_ambientes) return; // só o administrador mexe nos ambientes
      var redimensionar = ev.target.classList.contains("resize");
      var r = plan.getBoundingClientRect();
      var ini = { x: ev.clientX, y: ev.clientY, ax: a.x, ay: a.y, aw: a.w, ah: a.h };
      var moveu = false;
      sala.setPointerCapture(ev.pointerId);

      function mover(m) {
        var dx = (m.clientX - ini.x) / r.width * 100;
        var dy = (m.clientY - ini.y) / r.height * 100;
        if (Math.abs(dx) + Math.abs(dy) > 0.3) moveu = true;
        if (redimensionar) {
          a.w = clamp(Math.round(ini.aw + dx), 5, 100 - a.x);
          a.h = clamp(Math.round(ini.ah + dy), 5, 100 - a.y);
        } else {
          a.x = clamp(Math.round(ini.ax + dx), 0, 100 - a.w);
          a.y = clamp(Math.round(ini.ay + dy), 0, 100 - a.h);
        }
        sala.style.left = a.x + "%";
        sala.style.top = a.y + "%";
        sala.style.width = a.w + "%";
        sala.style.height = a.h + "%";
      }

      function soltar() {
        sala.removeEventListener("pointermove", mover);
        sala.removeEventListener("pointerup", soltar);
        if (!moveu) return;
        evitarClickFantasma();
        post(urlDe("ambiente", a.id), { x: a.x, y: a.y, largura: a.w, altura: a.h }).catch(function () {});
      }

      sala.addEventListener("pointermove", mover);
      sala.addEventListener("pointerup", soltar);
    });
  }

  // ---------- desenho da planta
  function render() {
    plan.innerHTML = "";
    AMB.forEach(function (a) {
      var sala = el("div", "sala tipo-" + a.tipo_valor);
      if (a.w < 10 || a.h < 9) sala.classList.add("estreita");
      sala.dataset.id = a.id;
      sala.style.left = a.x + "%";
      sala.style.top = a.y + "%";
      sala.style.width = a.w + "%";
      sala.style.height = a.h + "%";
      if (selecionado && selecionado.tipo === "amb" && selecionado.id === a.id) sala.classList.add("sel");

      var itens = EQ.filter(function (e) { return e.ambiente === a.id; });
      sala.appendChild(el("span", "nome", a.nome));
      if (a.chamados > 0) {
        sala.appendChild(el("span", "selo-chamados", String(a.chamados)));
        if (calorToggle && calorToggle.checked) sala.classList.add("calor-" + Math.min(3, a.chamados));
      }
      var semPos = 0;
      itens.forEach(function (e) {
        var mk = criarMarcador(e);
        var x = e.x, y = e.y;
        if (x === null || y === null) { x = 14 + (semPos % 5) * 18; y = 40 + Math.floor(semPos / 5) * 24; semPos++; }
        mk.style.left = x + "%";
        mk.style.top = y + "%";
        sala.appendChild(mk);
      });
      if (dados.pode_editar_ambientes) sala.appendChild(el("span", "resize"));
      ligarSala(sala, a);
      plan.appendChild(sala);
    });
    if (!AMB.length) plan.appendChild(el("p", "vazio vazio-planta", "Cadastre ambientes para montar a planta."));
    aplicarFiltros();
    renderPainel();
    evitarRotulosSobrepostos();
    arrumarRotulosDosIcones();
  }

  // O nome do ambiente fica no alto; se algum ícone estiver por cima dele, o nome desce para a base da sala.
  function sobrepoe(r1, r2) { return r1.left < r2.right && r1.right > r2.left && r1.top < r2.bottom && r1.bottom > r2.top; }
  function evitarRotulosSobrepostos() {
    var salas = plan.querySelectorAll(".sala");
    for (var i = 0; i < salas.length; i++) {
      var sala = salas[i], nome = sala.querySelector(".nome");
      if (!nome || sala.classList.contains("estreita")) continue;
      sala.classList.remove("rot-baixo");
      var mks = sala.querySelectorAll(".mk");
      var bate = function () {
        var r = nome.getBoundingClientRect();
        for (var j = 0; j < mks.length; j++) if (sobrepoe(r, mks[j].getBoundingClientRect())) return true;
        return false;
      };
      if (bate()) { sala.classList.add("rot-baixo"); if (bate()) sala.classList.remove("rot-baixo"); }
    }
  }
  var _tRot = null;
  function reavaliarRotulos() { clearTimeout(_tRot); _tRot = setTimeout(function () { evitarRotulosSobrepostos(); arrumarRotulosDosIcones(); }, 120); }

  // Com "Patrimônios" ligado, o número aparece embaixo do ícone; se bater em outro ícone ou número, vai para o lado ou para cima.
  function arrumarRotulosDosIcones() {
    var mks = Array.prototype.slice.call(plan.querySelectorAll(".mk"));
    mks.forEach(function (m) { m.classList.remove("rot-dir", "rot-esq", "rot-cima"); });
    if (!plan.classList.contains("com-rotulos")) return;
    var vis = mks.filter(function (m) { var r = m.getBoundingClientRect(); return r.width > 0 && getComputedStyle(m).visibility !== "hidden" && getComputedStyle(m).opacity !== "0"; });
    var iconesR = vis.map(function (m) { return m.getBoundingClientRect(); });
    var postos = [];
    function bate(a, b) { return a.l < b.r && a.r > b.l && a.t < b.b && a.b > b.t; }
    vis.forEach(function (m, i) {
      var r = iconesR[i], w = (m.dataset.rot || "").length * 6.3 + 10, h = 15;
      var cx = r.left + r.width / 2, cy = r.top + r.height / 2;
      var opcoes = [
        ["", { l: cx - w / 2, t: r.bottom + 2 }],
        ["rot-dir", { l: r.right + 3, t: cy - h / 2 }],
        ["rot-esq", { l: r.left - 3 - w, t: cy - h / 2 }],
        ["rot-cima", { l: cx - w / 2, t: r.top - 2 - h }]
      ];
      var escolhida = opcoes[0];
      for (var k = 0; k < opcoes.length; k++) {
        var c = opcoes[k][1], caixa = { l: c.l, r: c.l + w, t: c.t, b: c.t + h }, livre = true;
        for (var j = 0; j < iconesR.length && livre; j++) {
          if (j !== i && bate(caixa, { l: iconesR[j].left, r: iconesR[j].right, t: iconesR[j].top, b: iconesR[j].bottom })) livre = false;
        }
        for (var q = 0; q < postos.length && livre; q++) if (bate(caixa, postos[q])) livre = false;
        if (livre) { escolhida = opcoes[k]; break; }
      }
      var c2 = escolhida[1];
      postos.push({ l: c2.l, r: c2.l + w, t: c2.t, b: c2.t + h });
      if (escolhida[0]) m.classList.add(escolhida[0]);
    });
  }
  window.addEventListener("resize", reavaliarRotulos);
  window.addEventListener("load", reavaliarRotulos);
  // o tamanho da planta muda com o zoom, com a proporção do desenho e com a tela cheia: refaz o cálculo sempre
  if (window.ResizeObserver) new ResizeObserver(reavaliarRotulos).observe(plan);

  function aplicarFiltros() {
    var q = busca.value.trim().toLowerCase();
    var acertos = 0;
    var marcadores = plan.querySelectorAll(".mk");
    for (var i = 0; i < marcadores.length; i++) {
      var mk = marcadores[i];
      var e = eqPorId(parseInt(mk.dataset.id, 10));
      var oculto = !!ocultas[e.categoria];
      var texto = (e.patrimonio + " " + e.nome + " " + e.modelo + " " + e.categoria + " " + e.categoria_label).toLowerCase();
      var bate = q !== "" && texto.indexOf(q) !== -1;
      mk.classList.toggle("oculto", oculto);
      mk.classList.toggle("hit", bate && !oculto);
      mk.classList.toggle("dim", q !== "" && !bate);
      if (bate && !oculto) acertos++;
    }
    contagemEl.textContent = q ? acertos + " encontrado(s)" : "";
  }

  function renderPainel() {
    painel.innerHTML = "";
    abas.forEach(function (b) { b.classList.toggle("ativa", b.dataset.aba === aba); });
    if (aba === "amb") { listaAmbientes(); return; }
    if (!selecionado) {
      painel.appendChild(el("p", "vazio", "Clique em um ambiente ou em um equipamento da planta para ver os detalhes."));
      return;
    }
    if (selecionado.tipo === "eq") {
      var e = eqPorId(selecionado.id);
      if (!e) { selecionado = null; renderPainel(); return; }
      var cab = el("h2", "cab-eq");
      var ic = el("i", "pt"); ic.style.background = e.categoria_cor || "#757575"; ic.innerHTML = icone(e.categoria);
      cab.appendChild(ic); cab.appendChild(document.createTextNode(" " + e.patrimonio + (e.nome ? " — " + e.nome : "")));
      painel.appendChild(cab);
      var dl = el("dl");
      [["Categoria", e.categoria_label], ["Fabricante", e.fabricante], ["Modelo", e.modelo], ["Número de série", e.numero_serie], ["Status", e.status_label], ["Ambiente", ambPorId(e.ambiente).nome], ["Observações", e.observacoes || "—"], ["Chamados em aberto", String(e.chamados_abertos || 0)]].forEach(function (p) {
        dl.appendChild(el("dt", null, p[0]));
        var dd = el("dd");
        if (p[0] === "Status") { dd.appendChild(el("span", "badge st-" + e.status, p[1])); } else { dd.textContent = p[1]; }
        dl.appendChild(dd);
      });
      painel.appendChild(dl);
      var acoes = el("div", "acoes");
      var link = el("a", "btn", "Abrir ficha completa");
      link.href = e.url;
      acoes.appendChild(link);
      var chamado = el("a", "btn sec", "Abrir chamado");
      chamado.href = dados.urls.chamado_novo.replace("/0/", "/" + e.id + "/");
      acoes.appendChild(chamado);
      painel.appendChild(acoes);
    } else {
      var am = ambPorId(selecionado.id);
      if (!am) { selecionado = null; renderPainel(); return; }
      painel.appendChild(el("h2", null, am.nome + " (" + am.tipo + ")" + (am.id === dados.estoque ? " · estoque" : "")));
      if (dados.pode_editar_ambientes) {
        var ed = el("a", "btn sec", "Editar ambiente");
        ed.href = dados.urls.ambiente_editar.replace("/0/", "/" + am.id + "/");
        ed.style.marginBottom = ".8rem";
        painel.appendChild(ed);
      }
      var itens = EQ.filter(function (x) { return x.ambiente === am.id; });
      if (!itens.length) {
        painel.appendChild(el("p", "vazio", "Nenhum equipamento associado a este ambiente."));
      } else {
        var tab = el("table");
        var cab = el("tr");
        ["Patrimônio", "Nome", "Status"].forEach(function (t) { cab.appendChild(el("th", null, t)); });
        tab.appendChild(cab);
        itens.forEach(function (x) {
          var tr = el("tr");
          var td = el("td");
          var l = el("a", null, x.patrimonio);
          l.href = "#";
          l.addEventListener("click", function (ev) { ev.preventDefault(); selecionar({ tipo: "eq", id: x.id }); });
          td.appendChild(l);
          tr.appendChild(td);
          tr.appendChild(el("td", null, x.nome || x.modelo));
          var ts = el("td"); ts.appendChild(el("span", "badge st-" + x.status, x.status_label)); tr.appendChild(ts);
          tab.appendChild(tr);
        });
        painel.appendChild(tab);
      }
    }
  }

  function listaAmbientes() {
    var ul = el("ul", "lista-amb");
    var cores = { setor: "#3b82f6", sala: "#10b981", atendimento: "#f59e0b", deposito: "#8b5cf6", outro: "#94a3b8" };
    AMB.forEach(function (a) {
      var n = EQ.filter(function (e) { return e.ambiente === a.id; }).length;
      var li = el("li");
      if (selecionado && selecionado.tipo === "amb" && selecionado.id === a.id) li.classList.add("sel");
      var cor = el("i", "cor"); cor.style.setProperty("--c", cores[a.tipo_valor] || "#94a3b8"); li.appendChild(cor);
      var t = el("div", "t"); t.appendChild(el("strong", null, a.nome)); t.appendChild(el("small", null, a.tipo)); li.appendChild(t);
      li.appendChild(el("span", "n", n + (n === 1 ? " item" : " itens")));
      if (a.chamados) li.appendChild(el("span", "n ch", String(a.chamados)));
      li.addEventListener("click", function () { selecionar({ tipo: "amb", id: a.id }); });
      ul.appendChild(li);
    });
    if (!AMB.length) ul.appendChild(el("p", "vazio", "Nenhum ambiente cadastrado."));
    painel.appendChild(ul);
  }

  // ---------- controles
  dados.categorias.forEach(function (c) {
    var chip = el("button", "chip");
    chip.type = "button";
    var cor = el("i", "pt");
    cor.style.background = c[2] || "#757575";
    cor.innerHTML = icone(c[0]);
    chip.appendChild(cor);
    chip.appendChild(document.createTextNode(" " + c[1]));
    chip.addEventListener("click", function () {
      ocultas[c[0]] = !ocultas[c[0]];
      chip.classList.toggle("off", !!ocultas[c[0]]);
      aplicarFiltros();
    });
    legenda.appendChild(chip);
  });

  busca.addEventListener("input", aplicarFiltros);

  // "Ícones" desligado mostra só o desenho da planta (mesas, cadeiras, guichês), sem os equipamentos por cima.
  function aplicarIcones() {
    plan.classList.toggle("sem-icones", !!iconesToggle && !iconesToggle.checked);
    arrumarRotulosDosIcones();
  }
  if (iconesToggle) iconesToggle.addEventListener("change", aplicarIcones);

  if (editToggle) {
    editToggle.addEventListener("change", function () {
      editando = editToggle.checked;
      plan.classList.toggle("editando", editando);
      dica.hidden = !editando;
      if (editando && iconesToggle && !iconesToggle.checked) { iconesToggle.checked = true; aplicarIcones(); } // para editar é preciso ver os ícones
    });
  }

  rotulosToggle.addEventListener("change", function () {
    plan.classList.toggle("com-rotulos", rotulosToggle.checked);
    arrumarRotulosDosIcones();
  });

  function aplicarZoom() {
    zoom = clamp(Math.round(zoom * 100) / 100, 1, 2.5);
    var disponivel = wrap.clientWidth - 20;
    var altura = Math.max(900, window.innerHeight - wrap.getBoundingClientRect().top - 40);
    var base = Math.min(disponivel, altura * proporcao);
    if (document.fullscreenElement) base = Math.min(disponivel, (window.innerHeight - 160) * proporcao);
    plan.style.width = Math.round(base * zoom) + "px";
    zoomReset.textContent = Math.round(zoom * 100) + "%";
  }
  window.addEventListener("resize", aplicarZoom);
  document.addEventListener("fullscreenchange", function () { setTimeout(aplicarZoom, 50); });
  zoomMais.addEventListener("click", function () { zoom += 0.25; aplicarZoom(); });
  zoomMenos.addEventListener("click", function () { zoom -= 0.25; aplicarZoom(); });
  zoomReset.addEventListener("click", function () { zoom = 1; aplicarZoom(); });

  telaCheia.addEventListener("click", function () {
    if (document.fullscreenElement) { document.exitFullscreen(); }
    else if (cartao.requestFullscreen) { cartao.requestFullscreen(); }
  });

  // Com a imagem da planta enviada, ela é o desenho de fundo e os ambientes viram áreas clicáveis por cima.
  function pronto() { aplicarZoom(); render(); legendaPlanta(); }
  function legendaPlanta() {
    var box = document.getElementById("legenda-planta");
    if (!box) return;
    box.innerHTML = "";
    [["setor", "Setor"], ["sala", "Sala"], ["atendimento", "Atendimento"], ["deposito", "Depósito"], ["outro", "Outros"]].forEach(function (t) {
      var sp = el("span", "tipo-leg"); sp.appendChild(el("i", "cor tipo-" + t[0])); sp.appendChild(document.createTextNode(t[1])); box.appendChild(sp);
    });
  }
  if (dados.fundo && dados.fundo.url) {
    plan.classList.add("com-fundo");
    plan.style.backgroundImage = 'url("' + dados.fundo.url + '")';
    var imagem = new Image();
    imagem.onload = function () {
      if (imagem.naturalWidth && imagem.naturalHeight) {
        proporcao = imagem.naturalWidth / imagem.naturalHeight;
        plan.style.aspectRatio = imagem.naturalWidth + " / " + imagem.naturalHeight;
      }
      aplicarZoom();
      evitarRotulosSobrepostos();
    };
    imagem.src = dados.fundo.url;
  } else if (areasToggle) {
    areasToggle.closest("label").hidden = true; // sem imagem, os ambientes já são a própria planta
  }
  areasToggle && areasToggle.addEventListener("change", function () { plan.classList.toggle("mostrar-areas", areasToggle.checked); });
  abas.forEach(function (b) { b.addEventListener("click", function () { aba = b.dataset.aba; renderPainel(); }); });
  calorToggle.addEventListener("change", render);

  var ver = parseInt(new URLSearchParams(location.search).get("ver"), 10);
  if (ver && eqPorId(ver)) { selecionado = { tipo: "eq", id: ver }; aba = "det"; }

  pronto();
})();