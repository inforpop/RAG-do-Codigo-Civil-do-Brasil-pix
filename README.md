# ⚖️ RAG do Código Civil do Brasil

Consulte o Código Civil (Lei 10.406/2002) em linguagem comum e anexe um PDF para saber se há indícios de inconstitucionalidade. Feito em Python e Flask, com um dashboard de duas abas: 💻 **Computação Clássica** e ⚛️ **Computação Quântica**.

![Qualidade, Agilidade e Simplicidade, e diploma de Ciência de Dados](static/img/diploma-qualidade.png)

## 📞 Meus Contatos

- 🌐 Site: [www.inforpop.com](https://www.inforpop.com)
- 📱 WhatsApp: [55 21 99961-8643](https://wa.me/5521999618643)
- ✉️ Email: inforpop@hotmail.com
- 🔗 LinkedIn: [Pedro Paulo Ribeiro](https://www.linkedin.com/in/pedro-paulo-ribeiro-pcd-1451498/)

## 💚 Contribuição Voluntária

O cabeçalho fica fixo na rolagem e traz um QR Code Pix de R$ 100,00 para a chave `inforpop@hotmail.com`. Clique nele para ampliar ou copiar o código. A chave, o valor e o nome ficam em `rag/pix.py`.

## 🚀 Como rodar

**Windows:** dê dois cliques em `iniciar_windows.bat`.

**Qualquer sistema:**

```bash
python -m venv .venv
source .venv/bin/activate        # no Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Abra http://127.0.0.1:5000.

## 📚 Texto completo da lei

O projeto já vem com 231 artigos, os mais consultados, em forma de **síntese** (não é o texto literal). Para usar a redação oficial de todos os artigos:

```bash
python importar_codigo_civil.py
```

O comando baixa o texto compilado do Planalto e cria `data/codigo_civil_completo.json`. Se o download falhar, abra a página no navegador, salve-a e rode `python importar_codigo_civil.py --arquivo pagina.htm`. Reinicie o `app.py` depois. Repita de tempos em tempos, porque a lei muda.

## 🔎 Como a análise de PDF funciona

1. O texto é extraído na memória. O arquivo não é gravado nem enviado a terceiros.
2. Cada frase passa por 24 verificações: 18 sobre a Constituição e 6 sobre a validade pelo Código Civil.
3. Os artigos citados são comparados com 7 entendimentos do STF, como a inconstitucionalidade do art. 1.790.
4. O resultado mostra o trecho, a página, a norma envolvida e a explicação.

**Limites:** é uma triagem por regras. Ela pode deixar passar problemas e apontar trechos regulares. PDF digitalizado (imagem) precisa de OCR antes. Só o Poder Judiciário declara a inconstitucionalidade, e o resultado não substitui um advogado.

Há três PDFs fictícios em `exemplos/` para testar.

## ⚛️ O que é quântico aqui

| Etapa | O que faz |
|---|---|
| Codificação em amplitudes | Pergunta e artigo viram estados de 7 qubits |
| Teste SWAP | Mede a semelhança entre eles, com 15 qubits e 4.096 medições |
| Grover | Aumenta a chance de medir os artigos relevantes |
| Rotações RY | Reúnem os alertas do PDF em um índice |

Os circuitos são **simulados** com NumPy, em computador comum. Para manter a página rápida, o circuito SWAP completo roda para o primeiro artigo; para os demais, o programa sorteia as medições a partir da probabilidade exata. O oráculo do Grover usa essas semelhanças já calculadas. É uma demonstração do método, sem ganho de velocidade. As regras jurídicas são iguais nas duas abas.

## 🤖 Resposta redigida por IA (opcional)

Sem configuração, a resposta usa o próprio conteúdo dos artigos. Se você definir `ANTHROPIC_API_KEY`, o Claude redige a resposta com base nos artigos recuperados. A pergunta e esses artigos são enviados à Anthropic, com custo na sua conta; os PDFs nunca são enviados. `ANTHROPIC_MODEL` troca o modelo.

## ☁️ Publicar no Heroku

```bash
git init
git add .
git commit -m "RAG do Código Civil do Brasil"
heroku create nome-do-seu-app
git push heroku HEAD:main
```

Rode o importador **antes** do commit, para o texto completo ir junto.

## 🧪 Testes

```bash
pip install pytest
python -m pytest
```

## 📁 Estrutura

```
app.py                      servidor Flask
importar_codigo_civil.py    importa o texto oficial do Planalto
rag/                        busca clássica, busca quântica, respostas e análise de PDF
data/                       artigos, princípios da Constituição e decisões do STF
templates/ e static/        dashboard
exemplos/                   PDFs fictícios
tests/                      testes automáticos
```
