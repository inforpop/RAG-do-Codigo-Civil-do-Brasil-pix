"""Análise de PDF: procura trechos que possam contrariar a Constituição ou o Código Civil.

É uma TRIAGEM por regras. Quem declara inconstitucionalidade é o Poder Judiciário (CF, arts. 97 e 102).
O arquivo é lido só na memória: não é gravado nem enviado a terceiros.
"""
import io
import logging
import re

import numpy as np
from pypdf import PdfReader

from .texto import formatar_numero, sem_acento

logging.getLogger("pypdf").setLevel(logging.ERROR)
MAX_PAGINAS = 200
MAX_CARACTERES = 1_500_000
PESO = {"alta": 0.8, "media": 0.3}


class ErroPDF(ValueError):
    pass


GRUPOS = (r"\b(negr[oa]s?|pret[oa]s?|indigenas?|mulher(es)?|homossexua(l|is)|gays?|lesbicas?|transexua(l|is)|"
          r"estrangeir[oa]s?|judeus?|muculman[oa]s?|evangelic[oa]s?|catolic[oa]s?|candomble|umbanda|"
          r"pessoas? com deficiencia|deficientes?|idos[oa]s?|raca|cor da pele|religiao|orientacao sexual)\b")
NEGA = r"(nao (sera|serao|podera|poderao|pode|podem|tera|terao|sao|e) (aceit|admitid|permitid|contratad|locad|alugad|vendid|atendid|frequentar|ingressar|trabalhar|adquirir|residir|ocupar|direito)|vedad[oa]|proibid[oa]|exclui|excluid[oa]s?|fica(m)? impedid)"

# (id, tipo, gravidade, título, expressões que precisam TODAS aparecer na frase, exceções, normas, explicação)
REGRAS = [
    ("discriminacao", "constitucional", "alta", "Discriminação de pessoas",
     [NEGA, GRUPOS], r"discrimina|preconceit|distincao|sem prejuizo|vedada a (recusa|exclusao)|menor(es)? de|violencia|assedio",
     ["art. 3º, IV", "art. 5º, caput e I"], ["11"],
     "O trecho parece restringir direitos por raça, sexo, religião, idade, deficiência ou condição semelhante."),
    ("filhos", "constitucional", "alta", "Diferença de direitos entre filhos",
     [r"filh[oa]s?", r"adotiv|adotad|fora do casamento|ilegitim|extraconjuga|socioafetiv", r"nao (tera|terao|herda|possu|faz|participa)|metade|exclu|sem direito|inferior|menor (parte|quinhao)"],
     r"mesmos direitos|iguais|igualdade|nao (tera|terao|havera) (distincao|diferenca|tratamento)",
     ["art. 227, § 6º"], ["1596", "1834"], "Filhos biológicos, adotivos ou havidos fora do casamento têm os mesmos direitos."),
    ("companheiro", "constitucional", "alta", "Companheiro tratado pior que cônjuge na herança",
     [r"companheir[oa]|uniao estavel", r"heranca|sucess|herda|bens deixados", r"metade d[oa] que|nao (tera|terao|tem|participa|herda)|sem direito|terco|inferior|companheir[oa]s?[^.;,]{0,30}exclu|exclu[^.;,]{0,25}companheir"],
     r"inconstituciona|mesmos direitos|equipara", ["art. 226, § 3º", "art. 5º, caput e I"], ["1790", "1829"],
     "O STF declarou inconstitucional a regra sucessória diferente para companheiros (Temas 498 e 809)."),
    ("homoafetiva", "constitucional", "alta", "Recusa à união entre pessoas do mesmo sexo",
     [r"mesmo sexo|homoafetiv", NEGA + r"|nao (sera|serao|e|sao) (reconhecid|considerad)|nao se reconhece"],
     r"discrimina|vedada a recusa|vedado recusar", ["art. 226, § 3º", "art. 5º, caput e I"], ["1723"],
     "O STF reconhece a união entre pessoas do mesmo sexo como entidade familiar (ADI 4.277 e ADPF 132)."),
    ("marido", "constitucional", "alta", "Desigualdade entre marido e mulher",
     [r"mulher|esposa", r"autorizacao (expressa |previa )?do (marido|esposo)|chefe d[ae] (familia|sociedade conjugal|casal)|obediencia ao marido|submissa"],
     r"autorizacao do marido ou|reciproc", ["art. 226, § 5º", "art. 5º, caput e I"], ["1511", "1566"],
     "Os direitos e deveres no casamento são iguais para os dois."),
    ("prisao", "constitucional", "alta", "Prisão por dívida",
     [r"\bpris(ao|oes)\b|\bpres[oa]\b", r"divida|inadimpl|nao pag|devedor|depositari|atraso|falta de pagamento"],
     r"aliment|vedad|proibid|nao (havera|cabe|se admite|podera|sera)", ["art. 5º, LXVII"], ["391", "389"],
     "Só a dívida de pensão alimentícia permite prisão civil; a do depositário infiel é ilícita (Súmula Vinculante 25)."),
    ("justica", "constitucional", "alta", "Impedimento de ir à Justiça",
     [r"renunci|abr(e|em|ir|indo) mao|nao pode(ra|rao|m)?|vedad|proibid|impedid", r"(recorrer|acesso|acionar|ingressar|ajuizar|propor|procurar)[^.;]{0,50}(judiciario|justica|acao|juizo|judicia)"],
     r"arbitra|foro|sem prejuizo|ninguem|nenhum|nao (impede|exclui|afasta)|vedada a renuncia|nao podera ser (impedid|vedad)", ["art. 5º, XXXV"], ["424", "166"],
     "Nenhuma lei pode afastar da Justiça lesão ou ameaça a direito; cláusula de renúncia geral tende a ser nula."),
    ("defesa", "constitucional", "alta", "Punição sem direito de defesa",
     [r"(sem|independente(mente)? de|dispensad[oa]s?|vedad[oa]|nao (cabe|cabera|havera))[^.;]{0,45}(defesa|contraditorio|recurso)", r"exclu|expuls|mult|sanc|punic|penalidad|perda|perder|rescis|demiss|processo"],
     r"nao (podera|sera|serao|poderao)[^.;]{0,60}sem|nenhum|ninguem|cerceament", ["art. 5º, LIV e LV"], ["57", "1085"],
     "Contraditório e ampla defesa também valem em associações e condomínios, segundo a jurisprudência do STF."),
    ("censura", "constitucional", "alta", "Censura ou autorização prévia para publicar",
     [r"censura|(autorizacao|licenca|aprovacao) previa", r"public|biografi|imprensa|jornal|obra|manifesta|opini|critica"],
     r"vedad|proibid|sem (censura|necessidade)|independe|dispensa|nao (depende|exige)|livre|engenharia|construcao|publicidade comercial|obras? (no|em|do) (imovel|apartamento|unidade)",
     ["art. 5º, IV e IX; art. 220"], ["20", "21"], "Publicações e biografias não dependem de autorização prévia (ADI 4.815)."),
    ("confisco", "constitucional", "alta", "Perda de propriedade sem indenização",
     [r"desapropria|confisc|perda d[oa]s? (propriedade|imove|bens|terreno)|toma(da|r) d[oa]", r"sem (qualquer |nenhuma |direito a |previa )*(indeniza|pagamento|compensa)|independente(mente)? de indeniza"],
     r"trabalho escravo|drogas|psicotropic|vedad|proibid|nao (podera|sera|havera)", ["art. 5º, XXII, XXIII e XXIV"], ["1228"],
     "A desapropriação exige, em regra, indenização justa e prévia."),
    ("casa", "constitucional", "alta", "Entrada na casa sem consentimento",
     [r"entrar|ingress|adentrar|acesso a[o ]|vistori", r"imovel|residencia|domicilio|casa|apartamento|moradia|unidade", r"sem (previ[oa] |qualquer |necessidade de |a )*(autorizacao|aviso|consentimento|mandado|ordem)|a qualquer (hora|momento)|independente(mente)? de (previ[oa] )?(aviso|autorizacao|consentimento)"],
     r"\bnao\b|vedad|proibid|ninguem|emergencia|incendio|flagrante", ["art. 5º, XI"], ["1210", "21"],
     "A casa de quem mora, inclusive alugada, é inviolável, salvo as exceções da Constituição."),
    ("dados", "constitucional", "alta", "Violação de sigilo ou de dados pessoais",
     [r"mensagens|correspondencia|comunicacoes|ligacoes|dados pessoais|dados bancarios|redes sociais", r"sem (o |a |seu |sua |previ[oa] )*(consentimento|autorizacao|conhecimento|aviso|ciencia)|independente(mente)? de (consentimento|autorizacao)"],
     r"\bnao\b|vedad|proibid|nenhum|ninguem|ilicit", ["art. 5º, XII e LXXIX", "art. 5º, V e X"], ["21"],
     "O sigilo das comunicações e a proteção de dados pessoais são direitos fundamentais."),
    ("associacao", "constitucional", "alta", "Associação obrigatória",
     [r"obrigad[oa]s?|obrigatori[oa]|compulsori[oa]|nao podera", r"(associar|filiar|associacao|filiacao|permanecer associad|desligar|desfiliar)[^.;]{0,40}(associa|sindicat|entidade|clube|cooperativa)"],
     r"ninguem|nao (e|sera|serao|estara) obriga|facultativ|livre|vedad", ["art. 5º, XVII e XX"], ["53"],
     "Ninguém pode ser obrigado a se associar ou a permanecer associado."),
    ("religiao", "constitucional", "alta", "Imposição ou proibição religiosa",
     [r"culto|religi|crenca|oracao|igreja|(?<!boa-)(?<!boa )(?<!ma-)(?<!ma )\bfe\b", r"obrigad[oa]|obrigatori[oa]|devera(o)? (participar|frequentar|professar|seguir)|proibid[oa]|vedad[oa]|nao podera"],
     r"discrimina|intolerancia|vedada a (imposicao|recusa|exclusao)|livre|ninguem|ensino religioso|organizac|entidade|instituic|imun", ["art. 5º, VI e VIII"], ["11"],
     "A liberdade de crença não pode ser imposta nem proibida."),
    ("degradante", "constitucional", "alta", "Tratamento degradante ou trabalho forçado",
     [r"castigo(s)? (fisico|corpora)|tortura|trabalho(s)? forcad|chibat|humilha|retencao d[oe]s? documentos? pessoa(l|is)|trabalh[^.;]{0,40}(sem (salario|remuneracao|descanso|folga))"],
     r"vedad|proibid|\bnao\b|ninguem|coib|combat|voluntari|crime|repud", ["art. 5º, III", "art. 7º", "art. 1º, III"], ["11", "166"],
     "A Constituição proíbe tratamento desumano ou degradante e garante direitos mínimos de trabalho."),
    ("retroativa", "constitucional", "media", "Efeito retroativo",
     [r"retroa(ge|gir|gira|tiv)|(contratos|direitos|situacoes|atos)[^.;]{0,30}(ja (celebrad|adquirid|constituid|consumad)|anteriores)", r"aplica|alcanc|atin|efeito|retroa|valer"],
     r"nao (retroa|se aplica|alcanc|atin|prejudic|tera efeito)|respeitad|ressalvad|preservad|sem efeito retroativo|vedad", ["art. 5º, XXXVI"], ["2035"],
     "Lei nova não pode prejudicar direito adquirido, ato jurídico perfeito ou coisa julgada. Verifique o alcance."),
    ("idoso_bens", "constitucional", "media", "Separação de bens imposta pela idade",
     [r"70|setenta|sessenta anos|60 anos", r"separacao (obrigatoria |total |legal )*de bens|regime de (separacao|bens)"],
     r"escritura publica|podera(o)? afastar|facultad", ["art. 230", "art. 5º, caput e I"], ["1641"],
     "Para o STF (Tema 1.236), o casal com pessoa maior de 70 anos pode afastar esse regime por escritura pública."),
    ("heranca_viva", "civil", "alta", "Negócio sobre herança de pessoa viva",
     [r"heranca|quinhao|direitos hereditarios|sucessao", r"pessoa viva|ainda viv[oa]|futura (heranca|sucessao)|heranca futura|em vida d[oe]"],
     r"doacao|vedad|proibid|nao pode", [], ["426", "166"], "O Código Civil proíbe contrato sobre herança de pessoa viva."),
    ("comissorio", "civil", "alta", "Credor fica com o bem automaticamente",
     [r"credor", r"ficar(a)? com|tornar-se-a (dono|proprietario)|passar(a)? a ser (dono|proprietario)|adquirir(a)? automaticamente|propriedade (plena )?passa", r"garantia|imovel|bem|veiculo|hipoteca|penhor"],
     r"vedad|proibid|\bnao podera\b|nula|leilao|fiduciari", [], ["1428"], "É o chamado pacto comissório, nulo no penhor, na anticrese e na hipoteca."),
    ("arbitrio", "civil", "media", "Cláusula ao puro arbítrio de uma parte",
     [r"exclusivo criterio|puro arbitrio|livre arbitrio|quando (bem )?(entender|quiser)|unilateralmente", r"alterar|modificar|reajust|rescindir|cancelar|aumentar|preco|valor|definir"],
     r"vedad|proibid|\bnao\b|ambas as partes|qualquer das partes", [], ["122", "473"], "O Código Civil proíbe sujeitar o efeito do negócio ao puro arbítrio de uma das partes."),
    ("prazo", "civil", "alta", "Mudança do prazo de prescrição",
     [r"prescri(cao|cional|cionais)|prescrever", r"reduzid|ampliad|alterad|pactua|acord|renunci"],
     r"nao pode|vedad|proibid|nos termos da lei|consumada", [], ["192"], "Os prazos de prescrição não podem ser alterados por acordo."),
    ("dolo_isento", "civil", "alta", "Isenção de responsabilidade ampla",
     [r"(nao (se )?responde|nao (sera|se) responsabiliz|isent[oa]|exime|sem responsabilidade)", r"ainda que|mesmo que|inclusive|em nenhuma hipotese|qualquer (dano|prejuizo)", r"dolo|culpa|dano|prejuizo|acident|negligencia"],
     r"forca maior|caso fortuito|causad[oa]s? por terceiros", [], ["424", "734", "927"], "Cláusula que afasta toda responsabilidade, sobretudo por dolo ou em transporte e adesão, tende a ser nula."),
    ("casamento_infantil", "civil", "alta", "Casamento abaixo da idade mínima",
     [r"casa(r|mento|rem)\b", r"(1[0-5]|dez|onze|doze|treze|catorze|quatorze|quinze) anos|menor(es)? de (16|dezesseis)"],
     r"nao (sera|e|pode)|vedad|proibid|impedid", ["art. 227"], ["1520", "1517"], "É proibido, em qualquer caso, o casamento de quem não completou 16 anos."),
]
COMPILADAS = [(r[:4], [re.compile(x) for x in r[4]], re.compile(r[5]), r[6], r[7], r[8]) for r in REGRAS]

CONTROLE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def extrair(dados):
    if b"%PDF-" not in dados[:1024]:
        raise ErroPDF("O arquivo não é um PDF válido.")
    try:
        leitor = PdfReader(io.BytesIO(dados))
        if leitor.is_encrypted and not leitor.decrypt(""):
            raise ErroPDF("O PDF está protegido por senha. Remova a senha e envie de novo.")
        total = len(leitor.pages)
        if total > MAX_PAGINAS:
            raise ErroPDF(f"O PDF tem {total} páginas; o limite é {MAX_PAGINAS}.")
        paginas = []
        for p in leitor.pages:
            paginas.append(CONTROLE.sub(" ", p.extract_text() or ""))
            if sum(map(len, paginas)) > MAX_CARACTERES:
                raise ErroPDF("O PDF tem texto demais para esta análise.")
    except ErroPDF:
        raise
    except Exception as e:
        raise ErroPDF("Não consegui ler o PDF. O arquivo pode estar corrompido.") from e
    if len("".join(paginas).strip()) < 40:
        raise ErroPDF("O PDF não tem texto legível; parece ser uma digitalização (imagem). "
                      "Passe um OCR no arquivo e envie de novo.")
    return paginas


def frases(paginas):
    saida = []
    for numero, texto in enumerate(paginas, 1):
        texto = re.sub(r"(\w)-\n(\w)", r"\1\2", texto)
        texto = re.sub(r"\n(?=\s*(cl[áa]usula|art\.?\s*\d|artigo|§|par[áa]grafo|[IVXLC]+\s*[-–]|\d+[.)]\s))", ".\n", texto, flags=re.I)
        texto = re.sub(r"\s+", " ", texto)
        for f in re.split(r"(?<=[;!?])\s+|(?<=\.)\s+(?=[\"“A-ZÁÉÍÓÚÂÊÔÃÕÀÇ§0-9.])(?<!\b[Aa]rt\.\s)(?<!\b[Nn]\.\s)(?<!\binc\.\s)", texto):
            f = f.strip(" .\n")
            if len(f) > 14:
                saida.append((numero, f))
    return saida


def tipo_documento(texto):
    t = sem_acento(texto[:6000])
    if re.search(r"camara municipal|prefeit[oa] (municipal|do municipio)|lei (ordinaria |complementar )?municipal|lei organica", t):
        return "Norma municipal", "municipal"
    if re.search(r"assembleia legislativa|governador|lei (ordinaria |complementar )?estadual|constituicao do estado", t):
        return "Norma estadual", "estadual"
    if re.search(r"projeto de lei|congresso nacional|medida provisoria|presidente da republica|proposta de emenda", t):
        return "Norma ou projeto federal", "federal"
    if re.search(r"acordao|sentenca|habeas corpus|recurso (especial|extraordinario)|\bexcelentissimo", t):
        return "Peça ou decisão judicial", "judicial"
    if re.search(r"testamento|testador", t):
        return "Testamento", "privado"
    if re.search(r"convencao (de|do) condominio|regimento interno|estatuto", t):
        return "Estatuto, convenção ou regimento", "privado"
    if re.search(r"contrat|locador|locatari|comprador|vendedor|clausula", t):
        return "Contrato", "privado"
    return "Documento", "outro"


COMPETENCIA = re.compile(
    r"(prazo|validade|nulidade|regime|regras?)[^.;]{0,40}(contrat|casament|heranca|locac|usucapiao|prescric)|"
    r"altera[^.;]{0,30}codigo civil|usucapiao|ordem de sucessao|regime de bens|capacidade civil|responsabilidade civil|"
    r"contratos? (privad|particular|de locacao|de aluguel)")


def achar_alertas(lista_frases, esfera):
    alertas = []
    for pagina, frase in lista_frases:
        f = sem_acento(frase)
        for (rid, tipo, grav, titulo), exigidas, excecao, cf, cc, texto in COMPILADAS:
            if all(x.search(f) for x in exigidas) and not excecao.search(f):
                alertas.append({"id": rid, "tipo": tipo, "gravidade": grav, "titulo": titulo, "pagina": pagina,
                                "trecho": frase[:420] + ("…" if len(frase) > 420 else ""), "cf": cf, "cc": cc, "explicacao": texto})
    if esfera in ("municipal", "estadual"):
        for pagina, frase in lista_frases:
            if COMPETENCIA.search(sem_acento(frase)):
                alertas.append({"id": "competencia", "tipo": "constitucional", "gravidade": "alta",
                                "titulo": "Possível invasão da competência da União", "pagina": pagina,
                                "trecho": frase[:420], "cf": ["art. 22, I"], "cc": [],
                                "explicacao": "Legislar sobre direito civil cabe privativamente à União. "
                                              "Norma estadual ou municipal sobre o tema tende ao vício formal."})
                break
    return alertas


def analisar(motor, dados, nome, modo="classica"):
    paginas = extrair(dados)
    texto = "\n".join(paginas)
    lista = frases(paginas)
    rotulo, esfera = tipo_documento(texto)
    alertas = achar_alertas(lista, esfera)

    # Dispositivos do Código Civil citados e que o STF já examinou.
    citados = motor.citados_codigo_civil(texto)
    stf = []
    for c in citados:
        for d in motor.artigos[motor.base["indice"][c]]["stf"]:
            stf.append({**d, "rotulo": f"Art. {formatar_numero(c)}"})

    constitucionais = [a for a in alertas if a["tipo"] == "constitucional"]
    civis = [a for a in alertas if a["tipo"] == "civil"]
    fortes = [a for a in constitucionais if a["gravidade"] == "alta"]
    invalido = [d for d in stf if d["situacao"] == "inconstitucional"]

    if fortes:
        nivel, titulo = "alto", "Há indícios de inconstitucionalidade"
    elif constitucionais or invalido:
        nivel, titulo = "medio", "Há pontos que pedem revisão"
    else:
        nivel, titulo = "baixo", "Nenhum indício de inconstitucionalidade encontrado"

    def contar(n, singular, plural):
        return f"{n} {singular if n == 1 else plural}"

    if nivel == "alto":
        resumo = contar(len(fortes), "trecho parece", "trechos parecem") + " contrariar a Constituição."
    elif invalido:
        resumo = "O documento cita artigo do Código Civil que o STF considerou inconstitucional. Veja se ele é aplicado ou só comentado."
    elif nivel == "medio":
        resumo = contar(len(constitucionais), "trecho depende", "trechos dependem") + " de interpretação."
    else:
        resumo = "As regras deste projeto não acharam conflito com a Constituição. Isso não garante que o documento seja constitucional."
    if civis:
        resumo += " Também " + contar(len(civis), "trecho pode ser inválido", "trechos podem ser inválidos") + " pelo Código Civil."
    if esfera == "privado" and fortes:
        resumo += " Em documento particular, o efeito costuma ser a nulidade da cláusula, e não a inconstitucionalidade em si."

    pesos = {}
    for a in constitucionais:
        pesos[a["id"]] = max(pesos.get(a["id"], 0), PESO[a["gravidade"]])
    pesos = list(pesos.values()) + ([PESO["media"]] if invalido else [])
    if modo == "quantica":
        indice = motor.quantica.indice_alerta(pesos)
    else:
        indice = float(1 - np.prod([1 - p for p in pesos])) if pesos else 0.0

    normas = {n["ref"]: n for n in motor.base["constituicao"]}
    for a in alertas:
        a["cf"] = [normas[r] for r in a["cf"]]
        a["cc"] = [motor.cartao(motor.base["indice"][c]) for c in a["cc"] if c in motor.base["indice"]]
    alertas.sort(key=lambda a: (a["tipo"] != "constitucional", a["gravidade"] != "alta", a["pagina"]))

    return {"modo": modo, "arquivo": nome, "paginas": len(paginas), "frases": len(lista), "tipo": rotulo,
            "nivel": nivel, "titulo": titulo, "resumo": resumo, "indice": round(indice, 3), "qubits": len(pesos),
            "alertas": alertas[:60], "total_alertas": len(alertas), "stf": stf,
            "relacionados": _relacionados(motor, lista, modo), "paginas_vazias": sum(len(p.strip()) < 20 for p in paginas)}


def _relacionados(motor, lista, modo, limite=5):
    """Recupera os artigos do Código Civil mais ligados ao documento, frase por frase."""
    soma = np.zeros(len(motor.artigos))
    passo = max(1, len(lista) // 150)
    for _, frase in lista[::passo]:
        itens, _, _ = motor.recuperar(frase, modo, limite=3)
        for i, p in itens:
            soma[i] += p
    ordem = [int(i) for i in np.argsort(-soma)[:limite] if soma[i] > 0]
    maximo = soma[ordem[0]] if ordem else 1
    ordem = [i for i in ordem if soma[i] >= 0.6 * maximo]
    return [motor.cartao(i, round(float(soma[i] / maximo), 3)) for i in ordem]
