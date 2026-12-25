"""Junta tudo: recuperar artigos (R), montar o contexto (A) e gerar a resposta (G)."""
import json
import os
import re
import time
import urllib.request

import numpy as np

from .base import LIVROS, carregar
from .classico import BuscaClassica
from .quantico import QUBITS, SHOTS, BuscaQuantica, swap_exato
from .texto import ARTIGO, formatar_numero, normalizar_numero, sem_acento

MIN_COSSENO = 0.13
MIN_FIDELIDADE = 0.10

# "art. 5 da Constituição", "artigo 7 da CLT": não são do Código Civil.
FORA = re.compile(r"\bart(?:igo)?s?\b\.?\s*[\d.]+.{0,20}(constituicao|\bcf\b|\bclt\b|\bcpc\b|\bcdc\b|codigo penal)")

# Perguntas de teste escritas para este projeto, com os artigos aceitos como resposta certa.
TESTES = [
    ("O cachorro do vizinho me mordeu, quem paga?", ["936"]),
    ("Postaram minha foto sem autorização", ["20"]),
    ("Com quantos anos a pessoa vira adulta perante a lei?", ["5"]),
    ("Comprei um carro usado com defeito escondido", ["441", "445"]),
    ("Meu vizinho faz barulho de madrugada", ["1277"]),
    ("Moro há 16 anos num terreno que não é meu", ["1238", "1242"]),
    ("Quem fica com a herança quando não há testamento?", ["1788", "1829"]),
    ("Posso deixar tudo para um amigo no testamento?", ["1789", "1846", "1857"]),
    ("A companheira em união estável tem direito à herança?", ["1790", "1829"]),
    ("Fiz um pix para a pessoa errada", ["876", "884"]),
    ("A multa do contrato está abusiva", ["413", "412"]),
    ("Meu pai pode vender a casa para o meu irmão sem falar comigo?", ["496"]),
    ("Pai desempregado pode pedir redução da pensão?", ["1699"]),
    ("Avós têm que pagar pensão?", ["1696"]),
    ("Fui ameaçado para assinar um contrato", ["151"]),
    ("A construtora entregou prédio com rachaduras", ["618"]),
    ("Quero deixar de ser fiador", ["835"]),
    ("Prazo para cobrar aluguel atrasado", ["206"]),
    ("Condômino que não paga a taxa do prédio", ["1336"]),
    ("Quanto tempo dura o mandato do síndico?", ["1347"]),
    ("O sócio responde com bens pessoais pela dívida da empresa?", ["50", "1052"]),
    ("Como mudar o regime de bens depois do casamento?", ["1639"]),
    ("Guarda dos filhos quando os pais não entram em acordo", ["1584", "1583"]),
    ("Uma menina de 15 anos pode casar?", ["1520", "1517"]),
    ("O filho adotivo tem os mesmos direitos?", ["1596"]),
    ("Herdeiro paga as dívidas do falecido?", ["1792"]),
    ("Meu filho quebrou a janela da loja, eu respondo?", ["932", "928"]),
    ("Apoio para pessoa com deficiência tomar decisões", ["1783-A"]),
    ("A mala foi extraviada na viagem de ônibus", ["734"]),
    ("Cobraram uma dívida que eu já paguei", ["940"]),
]


class Motor:
    def __init__(self):
        self.base = carregar()
        self.artigos = self.base["artigos"]
        self.classica = BuscaClassica(self.artigos)
        self.quantica = BuscaQuantica(self.classica)
        self.avaliacao = {m: self._avaliar(m) for m in ("classica", "quantica")}

    # ---------- Recuperação ----------
    def recuperar(self, texto, modo, limite=5):
        if modo == "quantica":
            pontos, psi = self.quantica.pontuar(texto)
            minimo = MIN_FIDELIDADE
            confianca = pontos
        else:
            pontos, confianca = self.classica.pontuar(texto)
            psi, minimo = None, MIN_COSSENO
        ordem = np.argsort(-pontos)[:limite]
        itens = []
        if len(ordem) and confianca[ordem[0]] >= minimo:
            corte = pontos[ordem[0]] * 0.35
            itens = [(int(i), float(pontos[i])) for i in ordem if pontos[i] >= corte and pontos[i] > 0]
        return itens, pontos, psi

    def _avaliar(self, modo):
        um = tres = 0
        for pergunta, certos in TESTES:
            achados = [self.artigos[i]["chave"] for i, _ in self.recuperar(pergunta, modo)[0]]
            um += bool(set(achados[:1]) & set(certos))
            tres += bool(set(achados[:3]) & set(certos))
        return {"acerto1": um / len(TESTES), "acerto3": tres / len(TESTES), "total": len(TESTES)}

    def cartao(self, i, pontos=None):
        a = self.artigos[i]
        return {"chave": a["chave"], "rotulo": a["rotulo"], "tema": a["tema"], "texto": a["texto"],
                "livro": a["livro"], "literal": a["literal"], "stf": a["stf"], "pontos": pontos}

    def citados(self, texto):
        """Artigos do Código Civil citados pelo número (ignora os da Constituição e de outras leis)."""
        chaves = []
        for m in ARTIGO.finditer(texto):
            resto = sem_acento(texto[m.end(): m.end() + 45])
            if re.search(r"constitui|\bcf\b|\bcpc\b|\bclt\b|\bcdc\b|codigo (penal|de |tribut)|decreto|\blei\b", resto):
                continue
            chaves.append(normalizar_numero(m.group(1), m.group(2)))
        return list(dict.fromkeys(c for c in chaves if c))

    def citados_codigo_civil(self, texto):
        """Em PDFs, só conta a citação que menciona o Código Civil ou usa número acima de 1.100."""
        texto = re.sub(r"\s+", " ", texto)
        achados = []
        for m in ARTIGO.finditer(texto):
            chave = normalizar_numero(m.group(1), m.group(2))
            perto = sem_acento(texto[m.end(): m.end() + 60])
            if chave in self.base["indice"] and (int(chave.split("-")[0]) > 1100 or re.match(r"[^.;]*?(codigo civil|\bcc\b)", perto)):
                achados.append(chave)
        return list(dict.fromkeys(achados))

    # ---------- Consulta ----------
    def consultar(self, pergunta, modo="classica"):
        inicio = time.perf_counter()
        citados = self.citados(pergunta)
        fixos = [self.base["indice"][c] for c in citados if c in self.base["indice"]]
        ausentes = [formatar_numero(c) for c in citados if c not in self.base["indice"]]
        achados, pontos, psi = self.recuperar(pergunta, modo)
        conhecidos, total = self.classica.cobertura(pergunta)
        fora = bool(FORA.search(sem_acento(pergunta))) and not citados
        if fora or (conhecidos <= 1 and total and conhecidos / total < 0.5):
            achados = []
        fraca = bool(achados) and not fixos and total > 1 and conhecidos / total <= 0.5
        ids = fixos or [] if ausentes else fixos + [i for i, _ in achados if i not in fixos]
        ids = ids[:5]
        cartoes = [self.cartao(i, round(float(pontos[i]), 4)) for i in ids]
        saida = {"modo": modo, "pergunta": pergunta, "artigos": cartoes, "ausentes": ausentes,
                 "resposta": self._responder(cartoes, ausentes, fora), "fraca": fraca, "gerador": "extrativo"}
        texto_ia = self._gerar_com_claude(pergunta, cartoes) if cartoes else None
        if texto_ia:
            saida["resposta"], saida["gerador"] = texto_ia, "claude"
        if modo == "quantica" and psi is not None and cartoes and not fixos:
            g = self.quantica.amplificar(pontos)
            barras = [{"nome": self.artigos[i]["rotulo"], "valor": int(g["contagens"][i])} for i in g["marcados"]]
            resto = SHOTS - sum(b["valor"] for b in barras)
            p0 = swap_exato(psi, self.quantica.estados[ids[0]])
            saida["quantico"] = {
                "qubits_dados": QUBITS, "qubits_swap": 2 * QUBITS + 1, "shots": SHOTS,
                "qubits_grover": g["qubits"], "iteracoes": g["iteracoes"], "marcados": len(g["marcados"]),
                "antes": g["antes"] * len(g["marcados"]), "depois": g["depois"], "barras": barras, "resto": resto,
                "fidelidade_exata": round(2 * p0 - 1, 4), "fidelidade_medida": round(float(pontos[ids[0]]), 4)}
        saida["ms"] = round((time.perf_counter() - inicio) * 1000, 1)
        return saida

    def _responder(self, cartoes, ausentes, fora=False):
        partes = []
        if fora and not cartoes:
            return ("Você citou artigo da Constituição ou de outra lei. Este projeto consulta o Código Civil "
                    "(Lei 10.406/2002). Tente o número de um artigo do Código Civil ou descreva a situação.")
        if ausentes:
            partes.append(f"O art. {', '.join(ausentes)} não está na base carregada. "
                          + ("Confira o número." if self.base["fonte"]["tipo"] == "completa" else
                             "Rode importar_codigo_civil.py para trazer o texto completo do Planalto."))
        if not cartoes:
            if not ausentes:
                partes.append("Não encontrei artigo do Código Civil com relação clara com a sua pergunta. "
                              "Tente descrever a situação com outras palavras ou informe o número do artigo.")
            return "\n\n".join(partes)
        c = cartoes[0]
        partes.append(f"{c['tema']} ({c['rotulo']}): {c['texto']}")
        for d in c["stf"]:
            aviso = "Atenção, regra inconstitucional" if d["situacao"] == "inconstitucional" else "Como o STF interpreta"
            partes.append(f"{aviso}: {d['resumo']} ({d['processo']})")
        if len(cartoes) > 1:
            partes.append("Veja também: " + "; ".join(f"{x['rotulo']} ({x['tema']})" for x in cartoes[1:4]) + ".")
        return "\n\n".join(partes)

    def _gerar_com_claude(self, pergunta, cartoes):
        """Opcional: só roda se ANTHROPIC_API_KEY estiver definida. PDFs nunca são enviados."""
        chave = os.environ.get("ANTHROPIC_API_KEY")
        if not chave:
            return None
        contexto = "\n".join(
            f"[{c['rotulo']}] {c['tema']}: {c['texto']} " + " ".join(f"STF, {d['processo']}: {d['resumo']}" for d in c["stf"])
            for c in cartoes)
        corpo = {
            "model": os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-6"), "max_tokens": 700,
            "system": ("Responda em português simples, somente com base nos artigos fornecidos do Código Civil "
                       "brasileiro, citando cada artigo usado. Se eles não bastarem, diga isso. Não dê parecer jurídico."),
            "messages": [{"role": "user", "content": f"Artigos:\n{contexto}\n\nPergunta: {pergunta}"}]}
        pedido = urllib.request.Request(
            "https://api.anthropic.com/v1/messages", data=json.dumps(corpo).encode(),
            headers={"content-type": "application/json", "x-api-key": chave, "anthropic-version": "2023-06-01"})
        try:
            with urllib.request.urlopen(pedido, timeout=25) as r:
                blocos = json.load(r)["content"]
            return "".join(b.get("text", "") for b in blocos).strip() or None
        except Exception:
            return None  # sem internet, chave inválida etc.: fica a resposta extrativa

    # ---------- Painel ----------
    def painel(self):
        nomes = [n for _, _, n in LIVROS]
        por_livro = [{"nome": n, "valor": sum(a["livro"] == n for a in self.artigos)} for n in nomes]
        return {"total": len(self.artigos), "stf": len(self.base["stf"]), "constituicao": len(self.base["constituicao"]),
                "fonte": self.base["fonte"], "por_livro": por_livro, "avaliacao": self.avaliacao,
                "decisoes": [{**d, "rotulos": [formatar_numero(a) for a in d["artigos"]]} for d in self.base["stf"]]}
