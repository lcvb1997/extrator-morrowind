"""Passos da extração: cada passo lê o .esm (ou resultados de passos anteriores) e grava arquivos
na pasta de saída. Usado pela linha de comando (`extrair.py`) e pela interface (`interface.py`).

Os arquivos gerados contêm texto do jogo (diário e diálogos), que pertence à Bethesda: use-os
apenas para a sua pesquisa e não os publique.
"""

import collections
import csv
import json
import os
import re
import time

import criterios
import morrowind_esm as me


def _json(obj, caminho, **kw):
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, **kw)


def _cabecalho(ws, larguras):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    for j, w in enumerate(larguras, 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="D9E2F3")
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")


# --- passos ----------------------------------------------------------------------------------
def passo_diario(esm, saida, ctx, log):
    r = me.extrair_diario(esm)
    ctx["diario"] = r["journal"]
    _json(r, os.path.join(saida, "diario_e_dados.json"), indent=1)
    log(
        f"{len(r['journal'])} missões, {sum(len(v) for v in r['journal'].values())} entradas de diário; "
        f"{len(r['travel'])} destinos de transporte; {len(r['regions'])} regiões; {sum(r['signs'].values())} placas."
    )


def passo_topicos(esm, saida, ctx, log):
    t = me.extrair_todos_os_topicos(esm)
    ctx["topicos"] = t
    _json(t, os.path.join(saida, "topicos_de_dialogo.json"))
    log(f"{len(t)} falas de tópico de diálogo.")


def _diario(esm, saida, ctx, log):
    if "diario" not in ctx:
        passo_diario(esm, saida, ctx, log)
    return ctx["diario"]


def passo_entradas(esm, saida, ctx, log):
    linhas = me.entradas_missao_principal(_diario(esm, saida, ctx, log))
    ctx["entradas"] = linhas
    with open(
        os.path.join(saida, "missao_principal_entradas.tsv"), "w", encoding="utf-8"
    ) as f:
        for q, i, marca, t in linhas:
            f.write(f"{q}\t{i}\t{marca}\t{t}\n")
    log(f"{len(linhas)} entradas do diário da missão principal.")


def passo_codificacao(esm, saida, ctx, log):
    try:
        from openpyxl import Workbook
    except ImportError:
        raise RuntimeError("Este passo precisa do openpyxl: pip install openpyxl")
    if "entradas" not in ctx:
        passo_entradas(esm, saida, ctx, log)
    if "topicos" not in ctx:
        passo_topicos(esm, saida, ctx, log)
    linhas = ctx["entradas"]
    wb = Workbook()
    ws = wb.active
    ws.title = "Diário - missão principal"
    ws.append(
        [
            "Nº",
            "Missão (ID)",
            "Índice",
            "Texto da entrada (original)",
            "Código",
            "Categoria",
            "Transporte",
            "Observação",
            "Validação do pesquisador",
        ]
    )
    cnt = collections.Counter()
    for n, (q, idx, _marca, texto) in enumerate(linhas, 1):
        c = criterios.codigo(n)
        cnt[c] += 1
        obs = (
            f"Variante da entrada {criterios.VAR[n]}."
            if c == "VAR"
            else criterios.NOTAS.get(n, "")
        )
        ws.append(
            [
                n,
                q,
                idx,
                texto,
                c,
                criterios.ROTULOS[c],
                "sim" if n in criterios.TRA else "",
                obs,
                "",
            ]
        )
    _cabecalho(ws, [6, 26, 8, 90, 8, 34, 10, 40, 24])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    tot = sum(cnt[k] for k in ("ROTA", "REF", "PER", "NOM"))
    ws2 = wb.create_sheet("Resumo")
    ws2.append(["Categoria", "Código", "Entradas", "% das instruções de deslocamento"])
    for k in ("ROTA", "REF", "PER", "NOM"):
        ws2.append(
            [
                criterios.ROTULOS[k],
                k,
                cnt[k],
                round(100 * cnt[k] / tot, 1) if tot else 0,
            ]
        )
    ws2.append(["Total de instruções de deslocamento", "", tot, 100.0])
    ws2.append([])
    ws2.append(["Variantes não contadas", "VAR", cnt["VAR"], ""])
    ws2.append(["Sem nova instrução de deslocamento", "SD", cnt["SD"], ""])
    ws2.append(["Total de entradas da missão principal", "", len(linhas), ""])
    ws2.append(["Entradas que remetem a marcador de interface", "", 0, ""])
    ws2.append([])
    ws2.append(["Critérios de codificação"])
    for k in ("ROTA", "REF", "PER", "NOM", "VAR", "SD"):
        ws2.append([k, criterios.ROTULOS[k]])
    ws2.append(
        [
            "Regra",
            "Hierarquia quando há mais de um tipo de indicação: ROTA > REF > PER > NOM. "
            "Retornos a contatos já conhecidos contam como SD.",
        ]
    )
    ws2.append(
        [
            "Fonte",
            "Morrowind.esm (versão original de 2002), registros DIAL/INFO do tipo Journal, "
            "IDs A1_, A2_, B1-B8_, C0-C3_ e CX_.",
        ]
    )
    _cabecalho(ws2, [52, 70, 12, 30])

    sp = [x for x in ctx["topicos"] if x["topic"].lower() == "specific place"]
    ws3 = wb.create_sheet("Diálogo - specific place")
    ws3.append(
        [
            "Nº",
            "Personagem",
            "Local (filtro)",
            "Texto (original)",
            "Direção cardeal",
            "Duplicata",
        ]
    )
    cardeal = re.compile(r"\b(north|south|east|west)", re.I)
    vistos = set()
    for n, x in enumerate(sp, 1):
        dup = x["text"] in vistos
        vistos.add(x["text"])
        ws3.append(
            [
                n,
                x["actor"],
                x["cell"],
                x["text"],
                "sim" if cardeal.search(x["text"]) else "não",
                "sim" if dup else "",
            ]
        )
    _cabecalho(ws3, [6, 18, 26, 100, 14, 10])
    wb.save(os.path.join(saida, "codificacao_diario_e_dialogos.xlsx"))
    log(
        "Codificação: "
        + ", ".join(f"{k} {cnt[k]}" for k in ("ROTA", "REF", "PER", "NOM", "VAR", "SD"))
        + f" (instruções de deslocamento: {tot}). Planilha gravada; a coluna de validação fica para você preencher."
    )


def passo_transporte(esm, saida, ctx, log):
    linhas = me.extrair_grade_e_transporte(esm)
    with open(
        os.path.join(saida, "transporte.csv"), "w", encoding="utf-8-sig", newline=""
    ) as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["classe", "personagem", "id", "origem", "destinos"])
        for r in linhas:
            w.writerow(
                [r["classe"], r["npc"], r["id"], r["origem"], " | ".join(r["destinos"])]
            )
    log(f"{len(linhas)} personagens de transporte.")


def passo_distancias(esm, saida, ctx, log):
    r = me.distancias_monte_vermelho(esm)
    _json(r, os.path.join(saida, "distancias_monte_vermelho.json"), indent=1)
    with open(
        os.path.join(saida, "distancias_monte_vermelho.csv"),
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(
            [
                "local",
                "celula",
                "ate_celula_mais_proxima_de_Red_Mountain",
                "ate_centroide",
            ]
        )
        for x in r["locais"]:
            w.writerow(
                [
                    x["local"],
                    x["celula"],
                    x["ate_celula_mais_proxima"],
                    x["ate_centroide"],
                ]
            )
    log(
        f"Red Mountain: {r['celulas_da_regiao']} células, centróide {r['centroide']} (1 célula = {me.CELULA} unidades)."
    )


def passo_placas(esm, saida, ctx, log):
    r = me.contar_placas(esm)
    _json(r, os.path.join(saida, "placas_de_sinalizacao.json"), indent=1)
    log(
        "Placas/postes: "
        + ", ".join(f"{k} {v}" for k, v in sorted(r["por_tipo"].items()))
    )


def passo_celulas(esm, saida, ctx, log):
    r = me.extrair_celulas_e_referencias(esm)
    _json(r, os.path.join(saida, "esm_cells.json"))
    log(
        f"{len(r['cells'])} células, {sum(len(c['refs']) for c in r['cells'])} referências."
    )


def _interiores(esm, saida, ctx, log):
    if "interiores" not in ctx:
        ctx["interiores"] = me.extrair_interiores(esm)
        log(
            f"{len(ctx['interiores']['cells'])} células interiores, {len(ctx['interiores']['objtype'])} objetos."
        )
    return ctx["interiores"]


def passo_repeticao(esm, saida, ctx, log):
    r, tabela = me.analisar_repeticao(_interiores(esm, saida, ctx, log))
    _json(r, os.path.join(saida, "repeticao_estrutural.json"), indent=1)
    with open(
        os.path.join(saida, "cavernas_e_tumulos.csv"),
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(
            [
                "Célula",
                "Tipo",
                "Kit de peças",
                "Peças arquitetônicas",
                "Peças distintas",
                "Maior sobreposição com outro local",
                "Local mais parecido",
                "Grupo de planta quase idêntica",
            ]
        )
        for x in tabela:
            w.writerow(
                [
                    x["celula"],
                    x["tipo"],
                    x["kit"],
                    x["pecas"],
                    x["pecas_distintas"],
                    x["maior_sobreposicao"],
                    x["local_mais_parecido"],
                    x["grupo"],
                ]
            )
    log(f"{len(tabela)} células na tabela célula a célula (cavernas_e_tumulos.csv).")
    for tipo, v in r.items():
        log(
            f"{tipo}: {v['n_cells']} células em {v['n_places']} locais; {v['dup_pairs']} pares com planta repetida "
            f"(≥50%); sobreposição mediana de peças (Jaccard) {v['jaccard_median']}."
        )


# (id, descrição, função)
PASSOS = [
    (
        "diario",
        "Diário, regiões/clima, transporte e feitiços (diario_e_dados.json)",
        passo_diario,
    ),
    (
        "topicos",
        "Todas as falas de diálogo por tópico (topicos_de_dialogo.json)",
        passo_topicos,
    ),
    (
        "entradas",
        "Entradas do diário da missão principal (missao_principal_entradas.tsv)",
        passo_entradas,
    ),
    (
        "codificacao",
        "Planilha de codificação ROTA/REF/PER/NOM (codificacao_diario_e_dialogos.xlsx)",
        passo_codificacao,
    ),
    (
        "transporte",
        "Rotas de transporte entre cidades (transporte.csv)",
        passo_transporte,
    ),
    (
        "distancias",
        "Distâncias em células até Red Mountain (distancias_monte_vermelho.csv)",
        passo_distancias,
    ),
    (
        "placas",
        "Placas e postes de sinalização (placas_de_sinalizacao.json)",
        passo_placas,
    ),
    (
        "repeticao",
        "Repetição estrutural em cavernas e túmulos (repeticao_estrutural.json, cavernas_e_tumulos.csv)",
        passo_repeticao,
    ),
    (
        "celulas",
        "Células e referências para o roteiro de capturas (esm_cells.json)",
        passo_celulas,
    ),
]
IDS = [p[0] for p in PASSOS]


def executar(esm_caminho, saida, passos=None, log=print, progresso=None):
    """Executa os passos escolhidos (todos, se `passos` for None). Devolve a lista de arquivos gerados."""
    passos = list(passos or IDS)
    desconhecidos = [p for p in passos if p not in IDS]
    if desconhecidos:
        raise ValueError("Passos desconhecidos: " + ", ".join(desconhecidos))
    if not os.path.isfile(esm_caminho):
        raise FileNotFoundError(f"Arquivo não encontrado: {esm_caminho}")
    os.makedirs(saida, exist_ok=True)
    antes = set(os.listdir(saida))
    t0 = time.time()
    log(f"Lendo {esm_caminho} ...")
    esm = me.Esm(esm_caminho)
    log(f"Arquivo carregado ({len(esm.dados) / 1e6:.1f} MB, somente leitura).")
    ctx = {}
    escolhidos = [p for p in PASSOS if p[0] in passos]
    for n, (pid, desc, fn) in enumerate(escolhidos, 1):
        if progresso:
            progresso(n - 1, len(escolhidos))
        log(f"[{n}/{len(escolhidos)}] {desc}")
        ini = time.time()
        fn(esm, saida, ctx, log)
        log(f"    concluído em {time.time() - ini:.0f} s")
    if progresso:
        progresso(len(escolhidos), len(escolhidos))
    novos = sorted(
        set(os.listdir(saida)) - antes
        | {
            f
            for f in os.listdir(saida)
            if os.path.getmtime(os.path.join(saida, f)) >= t0
        }
    )
    log(f"Pronto em {time.time() - t0:.0f} s. Arquivos em {saida}:")
    for f in novos:
        log("  " + f)
    return novos
