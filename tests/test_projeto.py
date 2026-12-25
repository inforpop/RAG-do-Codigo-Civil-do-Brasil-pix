import io
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from app import app, motor  # noqa: E402
from importar_codigo_civil import extrair_artigos  # noqa: E402
from rag.analise_pdf import achar_alertas  # noqa: E402
from rag.quantico import grover, swap_exato  # noqa: E402

cliente = app.test_client()
MODOS = ["classica", "quantica"]


def perguntar(texto, modo="classica"):
    return cliente.post("/api/consultar", json={"pergunta": texto, "modo": modo}).get_json()


def enviar(nome, modo="classica"):
    dados = (RAIZ / "exemplos" / nome).read_bytes()
    return cliente.post("/api/analisar", data={"pdf": (io.BytesIO(dados), nome), "modo": modo}).get_json()


def ids(frase, esfera="privado"):
    return {a["id"] for a in achar_alertas([(1, frase)], esfera)}


@pytest.mark.parametrize("modo", MODOS)
def test_busca_acerta(modo):
    assert motor.avaliacao[modo]["acerto3"] >= 0.9


@pytest.mark.parametrize("modo", MODOS)
def test_artigo_pelo_numero(modo):
    for escrita, chave in [("art. 1.641", "1641"), ("artigo 1240-A", "1240-A"), ("Art. 5º", "5"), ("o que diz o art 186?", "186")]:
        assert perguntar(escrita, modo)["artigos"][0]["chave"] == chave


def test_fora_do_assunto_e_artigo_ausente():
    assert perguntar("receita de bolo de cenoura")["artigos"] == []
    assert perguntar("art. 5 da Constituição")["artigos"] == []
    assert perguntar("art. 9999")["ausentes"] == ["9.999"]


def test_aviso_do_stf():
    assert "inconstitucional" in perguntar("art. 1.790")["resposta"]


@pytest.mark.parametrize("modo", MODOS)
def test_pdfs_de_exemplo(modo):
    um = enviar("exemplo_1_com_indicios.pdf", modo)
    assert um["nivel"] == "alto"
    assert {a["id"] for a in um["alertas"]} == {"discriminacao", "defesa", "justica", "companheiro"}
    assert um["stf"][0]["rotulo"] == "Art. 1.790"
    dois = enviar("exemplo_2_contrato_sem_indicios.pdf", modo)
    assert dois["nivel"] == "baixo" and dois["alertas"] == [] and dois["indice"] == 0
    tres = enviar("exemplo_3_lei_municipal.pdf", modo)
    assert {a["id"] for a in tres["alertas"]} == {"competencia", "retroativa"}


@pytest.mark.parametrize("frase,regra", [
    ("O imóvel não será alugado a homossexuais", "discriminacao"),
    ("O filho adotivo não terá direito à herança", "filhos"),
    ("Não será reconhecida a união entre pessoas do mesmo sexo", "homoafetiva"),
    ("A esposa só poderá trabalhar com autorização do marido", "marido"),
    ("O devedor que não pagar a dívida será preso", "prisao"),
    ("A publicação de biografia depende de autorização prévia do biografado", "censura"),
    ("O imóvel será desapropriado sem indenização", "confisco"),
    ("O locador poderá entrar no imóvel a qualquer momento", "casa"),
    ("A empresa poderá ler as mensagens do contratado sem o seu consentimento", "dados"),
    ("O morador é obrigado a se associar à associação de moradores", "associacao"),
    ("Os funcionários deverão participar do culto religioso", "religiao"),
    ("O contratado trabalhará sem remuneração e sem folga", "degradante"),
    ("O filho vende ao comprador sua herança futura", "heranca_viva"),
    ("Não pago o empréstimo, o credor ficará com o imóvel dado em garantia", "comissorio"),
    ("A empresa poderá alterar o preço a seu exclusivo critério", "arbitrio"),
    ("O prazo de prescrição fica reduzido para seis meses", "prazo"),
    ("A transportadora não responde por qualquer dano, ainda que por culpa sua", "dolo_isento"),
    ("Fica permitido o casamento a partir dos 14 anos", "casamento_infantil"),
])
def test_regras_encontram(frase, regra):
    assert regra in ids(frase)


@pytest.mark.parametrize("frase", [
    "É proibida a discriminação de mulheres, negros e idosos",
    "Os filhos adotivos terão os mesmos direitos dos demais filhos",
    "Não haverá prisão civil por dívida",
    "Nenhum associado será excluído sem direito de defesa",
    "É vedada a censura prévia a publicações",
    "Ninguém será obrigado a se associar à associação",
    "Os dados pessoais não serão compartilhados sem consentimento",
    "É vedada a tortura e o trabalho forçado",
    "Ninguém poderá ser impedido de recorrer ao Poder Judiciário",
    "A desapropriação não poderá ocorrer sem indenização",
    "O inadimplente de pensão alimentícia está sujeito à prisão civil",
    "O companheiro terá os mesmos direitos do cônjuge na herança",
    "É proibido fumar nas áreas comuns do prédio",
    "Não é permitido o ingresso de menores de 18 anos desacompanhados",
    "A lei não se aplica aos contratos já celebrados",
    "As partes elegem o foro da comarca para ajuizar qualquer ação",
])
def test_regras_nao_exageram(frase):
    assert ids(frase) == set()


def test_a_propria_lei_quase_nao_gera_alerta():
    """O Código e a Constituição não podem ser acusados pela triagem (fora os casos do STF)."""
    falsos = [(a["chave"], x) for a in motor.artigos for x in ids(a["texto"])]
    falsos += [(n["ref"], x) for n in motor.base["constituicao"] for x in ids(n["texto"])]
    assert falsos == [("1641", "idoso_bens")]


def test_entradas_invalidas():
    assert cliente.post("/api/consultar", json={"pergunta": ""}).status_code == 400
    assert cliente.post("/api/consultar", json=["x"]).status_code == 400
    assert cliente.post("/api/consultar", json={"pergunta": "herança", "modo": "x"}).status_code == 400
    assert cliente.post("/api/analisar", data={}).status_code == 400
    assert cliente.post("/api/analisar", data={"pdf": (io.BytesIO(b"nao sou pdf"), "a.pdf")}).status_code == 422
    assert cliente.post("/api/analisar", data={"pdf": (io.BytesIO(b"%PDF-1.4 quebrado"), "a.pdf")}).status_code == 422
    assert cliente.post("/api/analisar", data={"pdf": (io.BytesIO(b"x" * 11 * 1024 * 1024), "a.pdf")}).status_code == 413
    assert cliente.get("/api/artigo/abc").status_code == 400


def test_circuitos():
    psi, phi = motor.quantica.estados[0], motor.quantica.estados[5]
    assert abs(2 * swap_exato(psi, phi) - 1 - (psi @ phi) ** 2) < 1e-9
    assert abs(2 * swap_exato(psi, psi) - 2) < 1e-9
    prob, qubits, _ = grover(231, [3, 10])
    assert qubits == 8 and abs(prob.sum() - 1) < 1e-9 and prob[[3, 10]].sum() > 0.95


def test_importador():
    html = """<p>TÍTULO I</p><p>DAS PESSOAS</p><p>Art. 1<sup><u>o</u></sup> Toda pessoa.</p>
    <p><strike>Art. 2o Redação antiga.</strike></p><p>Art. 2<sup>o</sup> Redação nova.</p><p>§ 1º Parágrafo.</p>
    <p>Art. 10. Décimo.</p><p>Art. 48-A. Quarenta e oito A.</p><p>Art. 1.052. Fora de sequência.</p>"""
    a = {x["chave"]: x for x in extrair_artigos(html)}
    assert set(a) == {"1", "2", "10", "48-A"}
    assert a["1"]["texto"] == "Toda pessoa." and a["1"]["titulo"] == "DAS PESSOAS"
    assert a["2"]["texto"] == "Redação nova. § 1º Parágrafo."
    capitulo = extrair_artigos("<p>CAPÍTULO I<br>DA PERSONALIDADE</p><p>Art. 1º Um.</p><p>CAPÍTULO II</p><p>DOS BENS</p><p>Art. 2º Dois.</p>")
    assert [x["titulo"] for x in capitulo] == ["DA PERSONALIDADE", "DOS BENS"]
    fim = "".join(f"<p>Art. {n:,}. Texto {n}.</p>".replace(",", ".") for n in range(1, 2047))
    fim += "<p>Brasília, 10 de janeiro de 2002</p><p>ÍNDICE</p><p>Art. 2.046. Índice.</p>"
    lista = extrair_artigos(fim)
    assert len(lista) == 2046 and lista[-1]["texto"] == "Texto 2046."


def test_pix():
    from rag.pix import copia_e_cola, crc16
    assert crc16("123456789") == "29B1"          # valor de referência do CRC16-CCITT
    codigo, campos = copia_e_cola(), {}
    assert codigo[-4:] == crc16(codigo[:-4])
    i = 0
    while i < len(codigo):
        n = int(codigo[i + 2:i + 4])
        campos[codigo[i:i + 2]] = codigo[i + 4:i + 4 + n]
        i += 4 + n
    assert i == len(codigo)
    assert campos["26"] == "0014br.gov.bcb.pix0120inforpop@hotmail.com"
    assert (campos["53"], campos["54"], campos["58"]) == ("986", "100.00", "BR")
    html = cliente.get("/").get_data(as_text=True)
    assert "Contribuição Voluntária" in html and codigo in html


def test_pagina_inicial():
    html = cliente.get("/").get_data(as_text=True)
    for trecho in ("Computação Clássica", "Computação Quântica", "wa.me/5521999618643", "inforpop@hotmail.com",
                   "pedro-paulo-ribeiro-pcd-1451498", "diploma-qualidade.png"):
        assert trecho in html
