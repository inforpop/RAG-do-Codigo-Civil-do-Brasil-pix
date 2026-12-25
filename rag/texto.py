"""Tratamento de texto em português: acentos, palavras vazias, radicais e sinônimos."""
import re
import unicodedata

VAZIAS = set("""a o as os um uma uns umas de do da dos das em no na nos nas por pelo pela pelos pelas
para com sem sob sobre entre ate e ou mas que se nao sim ao aos seu sua seus suas meu minha meus minhas
ele ela eles elas eu voce nos este esta isto esse essa isso aquele aquela qual quais quando quem como onde
ser sao foi era estar esta tem ter ha mais menos muito ja so tambem salvo outro outra outros outras art
artigo artigos codigo civil lei brasil brasileiro posso pode podem fazer faz diz fala tenho deve devo quero
saber acontece caso casos lhe lhes cada todo toda todos todas""".split())

# Radicais do dia a dia -> termos da lei. Ajuda quem não fala "juridiquês".
SINONIMOS = {
    "aluguel": "locacao", "alugar": "locacao", "inquilino": "locacao", "divorciar": "divorcio",
    "xingar": "honra ofensa", "xingou": "honra ofensa", "xingaram": "honra ofensa",
    "cachorro": "animal", "gato": "animal", "cao": "animal", "mordeu": "animal dano",
    "bateu": "acidente dano culpa", "batida": "acidente dano culpa", "bateram": "acidente dano culpa",
    "namorado": "uniao estavel", "namorada": "uniao estavel", "companheira": "companheiro",
    "barulho": "sossego vizinhanca", "barulhento": "sossego vizinhanca", "vizinha": "vizinho",
    "gay": "homoafetiva", "homossexual": "homoafetiva", "falecido": "morte", "morreu": "morte",
    "celular": "movel", "pix": "transferencia indevido", "zap": "whatsapp", "defeituoso": "defeito vicio",
    "esposa": "conjuge", "marido": "conjuge", "ltda": "limitada", "rescindir": "resolucao contrato",
}
SUFIXOS = ("amentos", "imentos", "amento", "imento", "idades", "idade", "adores", "ador", "adora",
           "acoes", "acao", "icoes", "icao", "mente", "ancia", "encia", "ismos", "ismo", "ista",
           "aveis", "ivel", "iveis", "avel", "ados", "adas", "idos", "idas", "ado", "ada", "ido", "ida",
           "ando", "endo", "indo", "arem", "erem", "irem", "aram", "eram", "iram", "oes", "ais", "eis",
           "ar", "er", "ir", "es", "as", "os", "is", "ou", "eu", "am", "em", "a", "e", "o", "s")


def sem_acento(texto):
    base = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in base if unicodedata.category(c) != "Mn")


def radical(palavra):
    for sufixo in SUFIXOS:
        if palavra.endswith(sufixo) and len(palavra) - len(sufixo) >= 4:
            return palavra[: -len(sufixo)]
    return palavra


def tokens(texto, expandir=False):
    palavras = re.findall(r"[a-z0-9]+", sem_acento(texto))
    if expandir:
        extras = []
        for p in palavras:
            extras += SINONIMOS.get(p, "").split()
        palavras += extras
    return [radical(p) for p in palavras if p not in VAZIAS and len(p) > 1]


ARTIGO = re.compile(r"\b(?:art|arts|artigo|artigos)\b\.?\s*(\d{1,2}\.\d{3}|\d{1,4})\s*(?:[º°]|o\b)?(?:\s*-\s*([a-z])\b)?", re.I)


def normalizar_numero(numero, letra=None):
    n = numero.replace(".", "").lstrip("0")
    return n + (f"-{letra.upper()}" if letra else "")


def formatar_numero(chave):
    """'1240-A' -> '1.240-A'; '5' -> '5º'."""
    numero, _, letra = chave.partition("-")
    n = int(numero)
    escrito = f"{n:,}".replace(",", ".") + ("º" if n < 10 else "")
    return escrito + (f"-{letra}" if letra else "")
