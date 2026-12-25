"use strict";
// Todo texto vindo do servidor ou do PDF entra por textContent, nunca como HTML.
function el(tag, props, ...filhos) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) k === "class" ? (n.className = v) : k in n ? (n[k] = v) : n.setAttribute(k, v);
  n.append(...filhos.filter(f => f !== null && f !== undefined && f !== false));
  return n;
}
const titulo = (icone, texto) => el("h3", {}, el("span", { "aria-hidden": "true" }, icone), " " + texto);
const mil = n => Number(n).toLocaleString("pt-BR");
const pct = n => (n * 100).toLocaleString("pt-BR", { maximumFractionDigits: 1 }) + "%";

// ---------- Abas ----------
const botoes = [...document.querySelectorAll("[role=tab]")];
function abrir(b, focar) {
  botoes.forEach(x => {
    const ativo = x === b;
    x.setAttribute("aria-selected", ativo);
    x.tabIndex = ativo ? 0 : -1;
    document.getElementById(x.getAttribute("aria-controls")).hidden = !ativo;
  });
  if (focar) b.focus();
}
botoes.forEach((b, i) => {
  b.addEventListener("click", () => { abrir(b); history.replaceState(null, "", "#" + b.dataset.aba); });
  b.addEventListener("keydown", e => {
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") abrir(botoes[(i + 1) % botoes.length], true);
  });
});
if (location.hash === "#quantica") abrir(botoes[1]);

// ---------- Cabeçalho fixo ----------
// O espaço reservado é sempre o do cabeçalho inteiro; assim a página não pula quando ele encolhe.
const cabecalho = document.getElementById("cabecalho"), raiz = document.documentElement;
function medir() {
  const rolou = raiz.classList.contains("rolou");
  raiz.classList.remove("rolou");
  raiz.style.setProperty("--cabecalho", cabecalho.offsetHeight + "px");
  raiz.classList.toggle("rolou", rolou);
}
const aoRolar = () => raiz.classList.toggle("rolou", scrollY > 60);
raiz.classList.add("fixo");
medir(); aoRolar();
addEventListener("scroll", aoRolar, { passive: true });
addEventListener("resize", medir);
addEventListener("load", medir);

// ---------- Pix ----------
const janela = document.getElementById("pix-janela"), codigoPix = document.getElementById("pix-codigo"), avisoPix = document.getElementById("pix-aviso");
document.getElementById("pix-abrir").addEventListener("click", () => { avisoPix.textContent = ""; janela.showModal(); });
document.getElementById("pix-fechar").addEventListener("click", () => janela.close());
janela.addEventListener("click", e => { if (e.target === janela) janela.close(); });
document.getElementById("pix-copiar").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText(codigoPix.value); avisoPix.textContent = "Código copiado."; }
  catch { codigoPix.select(); avisoPix.textContent = document.execCommand("copy") ? "Código copiado." : "Código selecionado. Use Ctrl+C para copiar."; }
});

// ---------- Comunicação ----------
async function pedir(url, opcoes) {
  let r;
  try { r = await fetch(url, opcoes); } catch { throw new Error("Sem conexão com o servidor. Confira se o app.py está rodando."); }
  const dados = await r.json().catch(() => ({ erro: "O servidor não respondeu como esperado. Tente de novo." }));
  if (!r.ok) throw new Error(dados.erro || "Algo deu errado. Tente de novo.");
  return dados;
}
async function executar(form, saida, espera, tarefa) {
  const b = form.querySelector("button[type=submit]"), rotulo = b.textContent;
  b.disabled = true; b.textContent = espera;
  try { saida.replaceChildren(...await tarefa()); }
  catch (e) { saida.replaceChildren(el("p", { class: "erro" }, e.message)); }
  finally { b.disabled = false; b.textContent = rotulo; }
}

// ---------- Peças ----------
function barras(itens, maximo) {
  return el("ul", { class: "barras" }, ...itens.map(b => {
    const marca = el("span", { class: "b-marca" + (b.neutra ? " neutra" : "") });
    marca.style.width = (b.valor / maximo * 100) + "%";
    return el("li", { title: b.nome + ": " + mil(b.valor) }, el("span", { class: "b-nome" }, b.nome),
      el("span", { class: "b-trilho" }, marca, el("span", { class: "b-valor" }, mil(b.valor))));
  }));
}
function artigo(a, aberto) {
  return el("details", { open: !!aberto },
    el("summary", {}, el("strong", {}, a.rotulo), " " + a.tema + " ", el("span", {}, "(" + a.livro + ")")),
    el("p", {}, a.texto, a.literal ? "" : " (síntese)"),
    ...a.stf.map(d => el("p", {}, (d.situacao === "inconstitucional" ? "⛔ " : "⚖️ ") + d.resumo + " " + d.processo + ".")));
}

// ---------- Consulta ----------
function mostrarConsulta(d) {
  const nos = [el("div", { class: "resposta" },
    d.fraca && el("p", { class: "aviso" }, "⚠️ A relação com a pergunta é fraca. Tente dar mais detalhes."),
    ...d.resposta.split("\n\n").map(p => el("p", {}, p)))];
  if (d.artigos.length) nos.push(titulo("📚", "Artigos usados na resposta"), ...d.artigos.map((a, i) => artigo(a, i === 0 && d.gerador !== "extrativo")));
  if (d.quantico) {
    const q = d.quantico;
    const itens = [...q.barras, { nome: "Todos os outros", valor: q.resto, neutra: true }];
    nos.push(titulo("⚛️", "Medições depois do Grover"),
      barras(itens, Math.max(...itens.map(i => i.valor))),
      el("p", { class: "nota" }, "Em " + mil(q.shots) + " medições de " + q.qubits_grover + " qubits, com " + q.iteracoes +
        (q.iteracoes === 1 ? " iteração" : " iterações") + ", a chance de medir um artigo relevante passou de " + pct(q.antes) + " para " + pct(q.depois) + "."),
      el("p", { class: "nota" }, "Teste SWAP do primeiro artigo (" + q.qubits_swap + " qubits): fidelidade medida de " + pct(q.fidelidade_medida) + "; valor exato, " + pct(q.fidelidade_exata) + "."));
  }
  nos.push(el("p", { class: "nota" }, "Tempo da consulta: " + mil(d.ms) + " ms."));
  return nos;
}

// ---------- PDF ----------
const NIVEL = { alto: "⛔", medio: "⚠️", baixo: "✅" };
function mostrarPdf(d) {
  const nos = [el("div", { class: "veredito n-" + d.nivel }, el("h3", {}, NIVEL[d.nivel] + " " + d.titulo), el("p", {}, d.resumo)),
    el("p", { class: "nota" }, d.arquivo + ": " + d.tipo.toLowerCase() + ", " + d.paginas + (d.paginas === 1 ? " página" : " páginas") + ", " + mil(d.frases) + " frases lidas. " +
      "Índice de alerta: " + pct(d.indice) + (d.modo === "quantica" && d.qubits ? " (medido em " + d.qubits + (d.qubits === 1 ? " qubit" : " qubits") + ")" : "") + ". Ele resume os alertas e não é probabilidade de o documento ser inconstitucional.")];
  if (d.paginas_vazias) nos.push(el("p", { class: "aviso" }, "⚠️ " + d.paginas_vazias + (d.paginas_vazias === 1 ? " página sem texto legível ficou" : " páginas sem texto legível ficaram") + " fora da análise."));
  if (d.alertas.length) {
    nos.push(titulo("🔎", d.total_alertas > d.alertas.length ? "Primeiros " + d.alertas.length + " de " + d.total_alertas + " trechos" : "Trechos encontrados"));
    d.alertas.forEach(a => nos.push(el("div", { class: "alerta" },
      el("h4", {}, (a.gravidade === "alta" ? "⛔ " : "⚠️ ") + a.titulo),
      el("p", { class: "onde" }, "Página " + a.pagina + (a.tipo === "civil" ? ", possível invalidade pelo Código Civil" : ", possível conflito com a Constituição")),
      el("blockquote", {}, a.trecho), el("p", {}, a.explicacao),
      ...a.cf.map(n => el("p", {}, el("strong", {}, "Constituição, " + n.ref + ": "), n.texto)),
      ...a.cc.map(c => artigo(c)))));
  }
  if (d.stf.length) nos.push(titulo("⚖️", "Artigos citados que o STF já examinou"),
    ...d.stf.map(s => el("p", {}, el("strong", {}, s.rotulo + ": "), s.resumo + " " + s.processo + ".")));
  if (d.relacionados.length) nos.push(titulo("📚", "Artigos do Código Civil ligados ao documento"), ...d.relacionados.map(a => artigo(a)));
  return nos;
}

document.querySelectorAll(".painel").forEach(p => {
  const modo = p.dataset.modo, fc = p.querySelector(".f-consulta"), fp = p.querySelector(".f-pdf");
  const sc = p.querySelector(".saida-consulta"), sp = p.querySelector(".saida-pdf");
  fc.addEventListener("submit", e => {
    e.preventDefault();
    executar(fc, sc, "Consultando…", async () => mostrarConsulta(await pedir("/api/consultar", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ pergunta: fc.pergunta.value, modo }) })));
  });
  p.querySelectorAll(".exemplo").forEach(b => b.addEventListener("click", () => { fc.pergunta.value = b.textContent; fc.requestSubmit(); }));

  const campo = fp.querySelector("input"), zona = fp.querySelector(".solta"), botao = fp.querySelector("button"), texto = fp.querySelector(".solta-texto");
  const padrao = [...texto.childNodes];
  campo.addEventListener("change", () => {
    const f = campo.files[0];
    botao.disabled = !f;
    f ? texto.replaceChildren(el("strong", {}, f.name)) : texto.replaceChildren(...padrao);
  });
  ["dragenter", "dragover"].forEach(t => zona.addEventListener(t, () => zona.classList.add("sobre")));
  ["dragleave", "drop"].forEach(t => zona.addEventListener(t, () => zona.classList.remove("sobre")));
  fp.addEventListener("submit", e => {
    e.preventDefault();
    const f = campo.files[0];
    if (!f) return;
    if (f.size > 10 * 1024 * 1024) return sp.replaceChildren(el("p", { class: "erro" }, "O arquivo passa do limite de 10 MB."));
    const dados = new FormData(); dados.append("pdf", f); dados.append("modo", modo);
    executar(fp, sp, "Analisando…", async () => mostrarPdf(await pedir("/api/analisar", { method: "POST", body: dados })));
  });
});
