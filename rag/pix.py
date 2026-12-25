"""Pix "copia e cola" e QR Code da contribuição voluntária.

Para mudar a chave ou o valor, altere as constantes abaixo: o QR Code é refeito ao iniciar o app.
Formato: BR Code estático do Banco Central (padrão EMV, com CRC16).
"""
import segno

CHAVE = "inforpop@hotmail.com"
VALOR = "100.00"
NOME = "PEDRO PAULO RIBEIRO"   # até 25 letras, sem acento
CIDADE = "BRASIL"              # campo obrigatório: até 15 letras, sem acento


def _campo(codigo, valor):
    return f"{codigo}{len(valor):02d}{valor}"


def crc16(texto):
    """CRC16-CCITT (polinômio 0x1021, início 0xFFFF), exigido no fim do código."""
    crc = 0xFFFF
    for byte in texto.encode("ascii"):
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
    return f"{crc:04X}"


def copia_e_cola(chave=CHAVE, valor=VALOR, nome=NOME, cidade=CIDADE):
    conta = _campo("00", "br.gov.bcb.pix") + _campo("01", chave)
    corpo = (_campo("00", "01") + _campo("26", conta) + _campo("52", "0000") + _campo("53", "986")
             + _campo("54", valor) + _campo("58", "BR") + _campo("59", nome[:25]) + _campo("60", cidade[:15])
             + _campo("62", _campo("05", "***")) + "6304")
    return corpo + crc16(corpo)


def dados():
    codigo = copia_e_cola()
    qr = segno.make(codigo, error="l", micro=False)
    return {"codigo": codigo, "chave": CHAVE, "nome": NOME.title(),
            "valor": "R$ " + f"{float(VALOR):,.2f}".replace(",", "x").replace(".", ",").replace("x", "."),
            "imagem": qr.svg_data_uri(border=4, dark="#000", light="#fff", omitsize=True)}
