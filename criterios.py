"""Critérios de codificação das entradas do diário da missão principal (Apêndice B do TCC).

Os números são a posição da entrada na lista gerada por `morrowind_esm.entradas_missao_principal`
(missões em ordem alfabética do ID e, dentro de cada uma, por índice do diário).
A codificação é um julgamento do pesquisador, não uma saída automática do script; por isso fica
separada do código de extração e pode ser revisada sem mexer nele.

Hierarquia quando há mais de um tipo de indicação: ROTA > REF > PER > NOM.
Retornos a contatos já conhecidos contam como SD.
"""

ROTA = {19, 35, 88, 142}
REF = {14, 85, 94, 110, 119, 164, 165, 166, 167}
PER = {16, 17, 18, 107, 108, 109, 141, 260, 278, 311, 349}
NOM = {
    1,
    3,
    7,
    9,
    26,
    27,
    33,
    34,
    41,
    50,
    60,
    64,
    81,
    87,
    91,
    93,
    101,
    118,
    124,
    134,
    138,
    139,
    163,
    175,
    177,
    194,
    209,
    211,
    212,
    215,
    227,
    269,
    279,
    320,
    327,
    331,
    337,
    338,
    356,
}
VAR = {
    195: 194,
    321: 320,
    322: 320,
    323: 320,
    324: 320,
    325: 320,
    357: 356,
    266: 269,
}  # variante -> entrada-base
TRA = {119, 141}  # entradas que também indicam transporte

NOTAS = {
    17: "Remete às direções dadas por Elone no diálogo (tópico “specific place”).",
    81: "Instruções entregues em documento escrito (item).",
    109: "Declara que o local “não está nos mapas”.",
    119: "Também indica transporte (guild guide) e delegação a personagem para direções detalhadas.",
    141: "Transporte por barco a partir de ponto fixo.",
    164: "Enigma cujas pistas são marcos do ambiente (“the eye of the needle...”).",
    260: "Documento (livro) que lista as residências dos conselheiros.",
    278: "Documento (livro) que lista as residências dos conselheiros.",
    311: "Documento (livro) que lista as residências dos conselheiros.",
    349: "Mapa diegético entregue como item.",
}

ROTULOS = {
    "ROTA": "Ambiente: rota descrita por marcos",
    "REF": "Ambiente: localização por marco e/ou direção cardeal",
    "PER": "Fonte externa: personagem ou documento indica o caminho",
    "NOM": "Nominal: apenas o nome do destino",
    "VAR": "Variante de outra entrada (não contada)",
    "SD": "Sem nova instrução de deslocamento",
}


def codigo(n):
    """Código (ROTA, REF, PER, NOM, VAR ou SD) da entrada de número n."""
    if n in ROTA:
        return "ROTA"
    if n in REF:
        return "REF"
    if n in PER:
        return "PER"
    if n in NOM:
        return "NOM"
    if n in VAR:
        return "VAR"
    return "SD"
