"""Gera os três PDFs fictícios de demonstração (precisa de: pip install reportlab)."""
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

AQUI = Path(__file__).parent
DOCS = {
    "exemplo_1_com_indicios.pdf": ("REGIMENTO INTERNO DO CLUBE EXEMPLO (DOCUMENTO FICTÍCIO)", [
        "Art. 1. O clube tem por finalidade promover o lazer de seus associados.",
        "Art. 2. Não serão aceitas mulheres nos cargos de diretoria do clube.",
        "Art. 3. O associado inadimplente poderá ser excluído sem direito de defesa, por decisão do presidente.",
        "Art. 4. O associado renuncia ao direito de recorrer ao Poder Judiciário contra as decisões da diretoria.",
        "Art. 5. As mensalidades vencem no dia dez de cada mês.",
        "Art. 6. Na morte do associado, o companheiro em união estável não terá direito à herança do título, conforme o art. 1.790 do Código Civil."]),
    "exemplo_2_contrato_sem_indicios.pdf": ("CONTRATO DE LOCAÇÃO RESIDENCIAL (DOCUMENTO FICTÍCIO)", [
        "Cláusula 1. O locador cede ao locatário o uso do imóvel residencial pelo prazo de trinta meses.",
        "Cláusula 2. O aluguel mensal vence no dia cinco e será reajustado uma vez por ano pelo IPCA.",
        "Cláusula 3. O atraso no pagamento sujeita o locatário a multa de dois por cento e juros de um por cento ao mês.",
        "Cláusula 4. O locador não poderá entrar no imóvel sem autorização do locatário, salvo emergência.",
        "Cláusula 5. É vedada qualquer discriminação por raça, sexo, cor, religião ou idade.",
        "Cláusula 6. Fica eleito o foro da situação do imóvel para resolver as questões deste contrato."]),
    "exemplo_3_lei_municipal.pdf": ("PROJETO DE LEI MUNICIPAL (DOCUMENTO FICTÍCIO)", [
        "A Câmara Municipal de Cidade Exemplo decreta:",
        "Art. 1. Esta lei altera, no âmbito do Município, as regras dos contratos de locação entre particulares.",
        "Art. 2. O prazo de usucapião de imóveis urbanos no Município passa a ser de dois anos.",
        "Art. 3. Esta lei se aplica aos contratos já celebrados antes de sua publicação.",
        "Art. 4. Esta lei entra em vigor na data de sua publicação."]),
}
for nome, (titulo, itens) in DOCS.items():
    e = getSampleStyleSheet()
    e["BodyText"].fontSize, e["BodyText"].leading = 12, 18
    corpo = [Paragraph(titulo, e["Title"]), Spacer(1, 16)]
    for i in itens:
        corpo += [Paragraph(i, e["BodyText"]), Spacer(1, 8)]
    SimpleDocTemplate(str(AQUI / nome), pagesize=A4, title=titulo, author="Exemplo fictício").build(corpo)
    print("criado", nome)
