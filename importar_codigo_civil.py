"""Baixa o texto compilado do Código Civil no Planalto e cria a base completa.

Uso:
    python importar_codigo_civil.py                     (baixa do site oficial)
    python importar_codigo_civil.py --arquivo pagina.htm (usa a página salva pelo navegador)

Depois, reinicie o app.py. Rode de novo de tempos em tempos para atualizar a lei.
"""
import argparse
import json
import re
import sys
import urllib.request
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

from rag.texto import formatar_numero, normalizar_numero

URL = "https://www.planalto.gov.br/ccivil_03/leis/2002/l10406compilada.htm"
DESTINO = Path(__file__).resolve().parent / "data" / "codigo_civil_completo.json"
MINIMO = 1900   # o Código tem 2.046 artigos numerados; menos que isso indica leitura incompleta
INICIO = re.compile(r"^Art\s*\.?\s*(\d{1,2}\.\d{3}|\d{1,4})\s*(?:[º°]|o\b)?\s*(?:-\s*([A-Z])\b)?\s*[.\-–]?\s*", re.I)
TITULO = re.compile(r"^(LIVRO|T[ÍI]TULO|SUBT[ÍI]TULO|CAP[ÍI]TULO|SE[ÇC][ÃA]O|SUBSE[ÇC][ÃA]O|P A R T E|PARTE)\b", re.I)


class Extrator(HTMLParser):
    """Transforma a página em parágrafos, descartando o texto riscado (redação antiga)."""
    BLOCOS = {"p", "div", "br", "tr", "td", "li", "h1", "h2", "h3", "h4", "h5"}
    IGNORAR = {"strike", "s", "del", "script", "style", "head"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.partes, self.pulando = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.IGNORAR:
            self.pulando += 1
        elif tag in self.BLOCOS:
            self.partes.append("\n" if tag != "br" else " ")

    def handle_endtag(self, tag):
        if tag in self.IGNORAR:
            self.pulando = max(0, self.pulando - 1)
        elif tag in self.BLOCOS and tag != "br":
            self.partes.append("\n")

    def handle_data(self, dado):
        if not self.pulando:
            self.partes.append(re.sub(r"\s+", " ", dado))


def decodificar(bruto):
    try:
        return bruto.decode("utf-8")
    except UnicodeDecodeError:
        return bruto.decode("cp1252", errors="replace")


def extrair_artigos(html):
    e = Extrator()
    e.feed(html)
    e.close()
    linhas = [re.sub(r"\s+", " ", l).strip() for l in "".join(e.partes).split("\n")]
    artigos, atual, titulo, espera_titulo, ultimo = {}, None, "", False, 0
    for linha in filter(None, linhas):
        m = INICIO.match(linha)
        if m:
            chave = normalizar_numero(m.group(1), m.group(2))
            n = int(chave.split("-")[0]) if chave else 0
            # Só aceita numeração em sequência: evita artigos de outras leis e o índice final.
            if chave and ultimo <= n <= ultimo + 60 and n <= 2046:
                atual, ultimo, espera_titulo = chave, n, False
                artigos[chave] = {"chave": chave, "titulo": titulo, "texto": linha[m.end():].strip()}
                continue
        if ultimo >= 2046 and re.match(r"^(Bras[íi]lia|[ÍI]NDICE)", linha):
            break
        if TITULO.match(linha) and len(linha) < 160:
            atual = None
            resto = re.sub(r"^\s*([IVXLC]+(-[A-Z])?|[ÚU]NICO|GERAL|ESPECIAL)?\b[\s.:\-–]*", "", TITULO.sub("", linha))
            titulo = resto or titulo
            espera_titulo = not resto
        elif espera_titulo and len(linha) < 160:
            titulo, espera_titulo = linha, False
        elif atual:
            artigos[atual]["texto"] = (artigos[atual]["texto"] + " " + linha).strip()
    for a in artigos.values():
        a["texto"] = a["texto"] or "(Dispositivo sem texto vigente na versão compilada.)"
    return list(artigos.values())


def main():
    p = argparse.ArgumentParser(description="Importa o Código Civil completo")
    p.add_argument("--arquivo", help="página do Planalto salva no computador (.htm ou .html)")
    args = p.parse_args()
    if args.arquivo:
        bruto = Path(args.arquivo).read_bytes()
    else:
        print("Baixando", URL)
        pedido = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (rag-codigo-civil)"})
        try:
            with urllib.request.urlopen(pedido, timeout=90) as r:
                bruto = r.read()
        except OSError as erro:
            sys.exit(f"Não consegui baixar: {erro}\nAbra o endereço no navegador, salve a página e use --arquivo.")
    artigos = extrair_artigos(decodificar(bruto))
    numeros = {int(a["chave"].split("-")[0]) for a in artigos}
    if len(numeros) < MINIMO:
        sys.exit(f"Só reconheci {len(numeros)} artigos; o esperado é cerca de 2.046. Nada foi alterado.")
    DESTINO.write_text(json.dumps({"fonte": URL, "importado_em": date.today().strftime("%d/%m/%Y"), "artigos": artigos},
                                  ensure_ascii=False), encoding="utf-8")
    faltam = [formatar_numero(str(n)) for n in range(1, 2047) if n not in numeros]
    print(f"Pronto: {len(artigos)} artigos em {DESTINO.name}. Reinicie o app.py.")
    if faltam:
        print("Não reconhecidos (confira no site):", ", ".join(faltam[:30]))


if __name__ == "__main__":
    main()
