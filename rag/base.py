"""Carrega a base de conhecimento.

Se existir data/codigo_civil_completo.json (criado por importar_codigo_civil.py com o texto
oficial do Planalto), ele é usado. Senão, usa a base inicial data/artigos_base.txt, que traz
SÍNTESES dos artigos mais consultados, e não o texto literal da lei.
"""
import json
from pathlib import Path

from .texto import formatar_numero

DADOS = Path(__file__).resolve().parent.parent / "data"

LIVROS = [
    (1, 78, "Pessoas"), (79, 103, "Bens"), (104, 232, "Fatos jurídicos"),
    (233, 965, "Obrigações e contratos"), (966, 1195, "Empresa"), (1196, 1510, "Coisas"),
    (1511, 1783, "Família"), (1784, 2027, "Sucessões"), (2028, 2046, "Disposições finais"),
]


def livro_do_artigo(chave):
    n = int(chave.split("-")[0])
    for inicio, fim, nome in LIVROS:
        if inicio <= n <= fim:
            return nome
    return "Outros"


def _ler_base_inicial():
    artigos = {}
    for linha in (DADOS / "artigos_base.txt").read_text(encoding="utf-8").splitlines():
        if not linha.strip() or linha.startswith("#"):
            continue
        numero, tema, texto, leigas = linha.split("|")
        artigos[numero] = {"chave": numero, "tema": tema, "texto": texto, "leigas": leigas, "literal": False}
    return artigos


def carregar():
    iniciais = _ler_base_inicial()
    completo = DADOS / "codigo_civil_completo.json"
    fonte = {"tipo": "inicial", "descricao": "Base inicial com sínteses dos artigos mais consultados"}
    if completo.exists():
        dados = json.loads(completo.read_text(encoding="utf-8"))
        artigos = {}
        for item in dados["artigos"]:
            extra = iniciais.get(item["chave"], {})
            artigos[item["chave"]] = {
                "chave": item["chave"], "tema": extra.get("tema") or item.get("titulo") or "Código Civil",
                "texto": item["texto"], "leigas": extra.get("leigas", ""), "literal": True,
            }
        fonte = {"tipo": "completa", "descricao": f"Texto do Planalto importado em {dados['importado_em']}"}
    else:
        artigos = iniciais

    decisoes = json.loads((DADOS / "stf.json").read_text(encoding="utf-8"))
    por_artigo = {}
    for d in decisoes:
        for a in d["artigos"]:
            por_artigo.setdefault(a, []).append(d)

    lista = []
    for chave, a in artigos.items():
        a["rotulo"] = f"Art. {formatar_numero(chave)}"
        a["livro"] = livro_do_artigo(chave)
        a["stf"] = por_artigo.get(chave, [])
        lista.append(a)
    constituicao = json.loads((DADOS / "constituicao.json").read_text(encoding="utf-8"))
    return {"artigos": lista, "indice": {a["chave"]: i for i, a in enumerate(lista)},
            "stf": decisoes, "constituicao": constituicao, "fonte": fonte}
