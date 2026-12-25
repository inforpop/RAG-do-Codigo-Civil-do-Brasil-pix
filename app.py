"""Servidor Flask do RAG do Código Civil do Brasil."""
import os

from flask import Flask, jsonify, render_template, request

from rag.analise_pdf import ErroPDF, analisar
from rag.motor import Motor
from rag.pix import dados as dados_pix
from rag.texto import normalizar_numero

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
app.json.ensure_ascii = False
motor = Motor()
PIX = dados_pix()
MODOS = ("classica", "quantica")


@app.get("/")
def inicio():
    return render_template("index.html", painel=motor.painel(), pix=PIX)


@app.post("/api/consultar")
def consultar():
    dados = request.get_json(silent=True)
    dados = dados if isinstance(dados, dict) else {}
    pergunta, modo = str(dados.get("pergunta") or "").strip(), dados.get("modo", "classica")
    if modo not in MODOS:
        return jsonify(erro="Modo inválido."), 400
    if len(pergunta) < 3:
        return jsonify(erro="Escreva uma pergunta ou o número de um artigo."), 400
    if len(pergunta) > 500:
        return jsonify(erro="A pergunta pode ter no máximo 500 caracteres."), 400
    return jsonify(motor.consultar(pergunta, modo))


@app.post("/api/analisar")
def analisar_pdf():
    arquivo, modo = request.files.get("pdf"), request.form.get("modo", "classica")
    if modo not in MODOS:
        return jsonify(erro="Modo inválido."), 400
    if not arquivo or not arquivo.filename:
        return jsonify(erro="Escolha um arquivo PDF."), 400
    try:
        return jsonify(analisar(motor, arquivo.read(), arquivo.filename[:120], modo))
    except ErroPDF as erro:
        return jsonify(erro=str(erro)), 422


@app.get("/api/artigo/<numero>")
def artigo(numero):
    n, _, letra = numero.partition("-")
    if not n.replace(".", "").isdigit():
        return jsonify(erro="Número de artigo inválido."), 400
    i = motor.base["indice"].get(normalizar_numero(n, letra or None))
    return jsonify(motor.cartao(i)) if i is not None else (jsonify(erro="Artigo não está na base."), 404)


@app.get("/api/painel")
def painel():
    return jsonify(motor.painel())


@app.get("/saude")
def saude():
    return jsonify(ok=True, artigos=len(motor.artigos))


@app.errorhandler(413)
def grande(_):
    return jsonify(erro="O arquivo passa do limite de 10 MB."), 413


@app.after_request
def cabecalhos(r):
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "SAMEORIGIN"
    r.headers["Referrer-Policy"] = "same-origin"
    return r


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)))
