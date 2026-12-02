"""Leitor somente-leitura do Morrowind.esm (formato TES3) e extratores usados na leitura documental.

Nada aqui altera o arquivo do jogo: o .esm é aberto apenas para leitura e os resultados são
devolvidos como estruturas Python simples (listas, dicionários), que o módulo `pipeline`
grava em JSON, CSV, TSV ou XLSX.

Referência do formato: UESP, "Morrowind Mod: ESM File Format" (https://en.uesp.net/wiki/Morrowind_Mod:ESM_File_Format).
"""

import collections
import itertools
import math
import re
import statistics
import struct

CELULA = 8192  # unidades de jogo por lado de uma célula exterior (~116 m; UESP, Mod Maker's Manual)


def zs(b):
    """String terminada em zero (cp1252) -> str."""
    return b.split(b"\0", 1)[0].decode("cp1252", "replace")


class Esm:
    """Carrega um .esm/.esp do TES3 na memória e permite percorrer seus registros."""

    def __init__(self, caminho):
        self.caminho = caminho
        with open(caminho, "rb") as f:
            self.dados = f.read()
        if self.dados[:4] != b"TES3":
            raise ValueError(
                "O arquivo não parece ser um .esm do Morrowind (cabeçalho TES3 ausente)."
            )

    def registros(self):
        """Gera (tipo, [(subtipo, bytes), ...]) para cada registro do arquivo."""
        dados, n, i = self.dados, len(self.dados), 0
        while i + 16 <= n:
            tipo = dados[i : i + 4].decode("ascii", "replace")
            tam = struct.unpack_from("<i", dados, i + 4)[0]
            corpo = dados[i + 16 : i + 16 + tam]
            i += 16 + tam
            subs, j, m = [], 0, len(corpo)
            while j + 8 <= m:
                st = corpo[j : j + 4].decode("ascii", "replace")
                ss = struct.unpack_from("<i", corpo, j + 4)[0]
                subs.append((st, corpo[j + 8 : j + 8 + ss]))
                j += 8 + ss
            yield tipo, subs


def campos(subs):
    d = collections.defaultdict(list)
    for k, v in subs:
        d[k].append(v)
    return d


# ---------------------------------------------------------------------------------------------
# 1. Diário, tópicos de diálogo, transporte, regiões, feitiços e placas
# ---------------------------------------------------------------------------------------------
TOPICOS_DE_DIRECAO = (
    "specific place",
    "someone in particular",
    "directions",
    "latest rumors",
    "little advice",
    "little secret",
    "services",
)


def extrair_diario(esm):
    """Percorre DIAL/INFO/NPC_/REGN/SPEL/CELL e devolve o diário e os dados auxiliares."""
    tipo_dial, atual = {}, None
    diario = collections.OrderedDict()  # id da missão -> entradas
    topicos = collections.defaultdict(list)
    transporte, regioes, feiticos = [], [], {}
    placas = collections.Counter()
    placas_celulas = collections.defaultdict(set)
    for rt, subs in esm.registros():
        d = campos(subs)
        if rt == "DIAL":
            atual = zs(d["NAME"][0])
            tipo_dial[atual] = d["DATA"][0][0] if d["DATA"] else None
        elif rt == "INFO" and atual is not None:
            t = tipo_dial.get(atual)
            texto = d["NAME"][0].decode("cp1252", "replace") if d["NAME"] else ""
            if t == 4:  # entrada de diário
                indice = struct.unpack_from("<i", d["DATA"][0], 4)[0]
                diario.setdefault(atual, []).append(
                    {
                        "index": indice,
                        "text": texto,
                        "title": bool(d["QSTN"]),
                        "finished": bool(d["QSTF"]),
                    }
                )
            elif t == 0 and atual.lower() in TOPICOS_DE_DIRECAO:
                topicos[atual].append(
                    {
                        "actor": zs(d["ONAM"][0]) if d["ONAM"] else "",
                        "cell": zs(d["ANAM"][0]) if d["ANAM"] else "",
                        "text": texto,
                    }
                )
        elif rt == "NPC_":
            nome = zs(d["FNAM"][0]) if d["FNAM"] else ""
            nid = zs(d["NAME"][0])
            for dn in d["DNAM"]:
                transporte.append({"npc": nid, "name": nome, "dest": zs(dn)})
            if d["DODT"] and not d["DNAM"]:
                transporte.append(
                    {
                        "npc": nid,
                        "name": nome,
                        "dest": "(exterior)",
                        "n": len(d["DODT"]),
                    }
                )
        elif rt == "REGN":
            w = d["WEAT"][0] if d["WEAT"] else b""
            regioes.append(
                {
                    "id": zs(d["NAME"][0]),
                    "name": zs(d["FNAM"][0]) if d["FNAM"] else "",
                    "weather": list(w),
                }
            )
        elif rt == "SPEL":
            sid = zs(d["NAME"][0]).lower()
            if any(
                x in sid
                for x in (
                    "mark",
                    "recall",
                    "intervention",
                    "levitat",
                    "water walk",
                    "jump",
                )
            ):
                feiticos[sid] = zs(d["FNAM"][0]) if d["FNAM"] else ""
        elif rt == "CELL":
            cname = zs(d["NAME"][0]) if d["NAME"] else ""
            flags, gx, gy = (
                struct.unpack_from("<iii", d["DATA"][0], 0) if d["DATA"] else (0, 0, 0)
            )
            rg = zs(d["RGNN"][0]) if d["RGNN"] else ""
            primeiro = d["NAME"][0] if d["NAME"] else None
            for k, v in subs:
                if k == "NAME" and v is not primeiro:
                    oid = zs(v).lower()
                    if (
                        ("sign" in oid and not oid.startswith("sign_"))
                        or oid.startswith("active_sign")
                        or "signpost" in oid
                    ):
                        placas[oid] += 1
                        placas_celulas[oid].add(
                            f"{cname or rg}[{gx},{gy}]" + (" int" if flags & 1 else "")
                        )
    return {
        "journal": diario,
        "topics": topicos,
        "travel": transporte,
        "regions": regioes,
        "signs": placas,
        "sign_cells": {k: sorted(v) for k, v in placas_celulas.items()},
        "spells": feiticos,
    }


def extrair_todos_os_topicos(esm):
    """Todas as falas de diálogo do tipo 'tópico' (INFO de DIAL tipo 0), com personagem e célula-filtro."""
    atual, tipo, saida = None, {}, []
    for rt, subs in esm.registros():
        if rt not in ("DIAL", "INFO"):
            continue
        d = campos(subs)
        if rt == "DIAL":
            atual = zs(d["NAME"][0])
            tipo[atual] = d["DATA"][0][0] if d["DATA"] else None
        elif tipo.get(atual) == 0:
            saida.append(
                {
                    "topic": atual,
                    "actor": zs(d["ONAM"][0]) if d["ONAM"] else "",
                    "cell": zs(d["ANAM"][0]) if d["ANAM"] else "",
                    "text": (
                        d["NAME"][0].decode("cp1252", "replace") if d["NAME"] else ""
                    ),
                }
            )
    return saida


# Missões que compõem a linha principal: A1_, A2_, B1_–B8_, C0_–C3_ e CX_.
ID_MISSAO_PRINCIPAL = re.compile(r"^(A1|A2|B\d|C\d|CX)_")
_CARDINAL = re.compile(
    r"\b(north|south|east|west|northeast|northwest|southeast|southwest|northern|southern|eastern|western)",
    re.I,
)
_RELATIVO = re.compile(
    r"\b(past|across|along|near|beyond|follow(?:ing)?|behind|between|on the (?:other|far) side|at the (?:end|foot|top|edge)|just (?:outside|off)|outside of|up the|down the|through the|over the|by the)\b",
    re.I,
)


def entradas_missao_principal(diario):
    """Lista ordenada (missão, índice, 'CR', texto) das entradas do diário da missão principal.

    A coluna de marcas indica de forma automática (e só como triagem) se o texto contém direção
    cardeal (C) e/ou termos de posição relativa (R). A numeração sequencial desta lista é a usada
    em `criterios.py`."""
    linhas = []
    for quest in sorted(k for k in diario if ID_MISSAO_PRINCIPAL.match(k)):
        for e in sorted(diario[quest], key=lambda e: e["index"]):
            t = re.sub(r"@|#", "", e["text"])
            marca = ("C" if _CARDINAL.search(t) else "-") + (
                "R" if _RELATIVO.search(t) else "-"
            )
            linhas.append((quest, e["index"], marca, t))
    return linhas


# ---------------------------------------------------------------------------------------------
# 2. Geografia: grade de células, rotas de transporte, distâncias até Red Mountain, placas
# ---------------------------------------------------------------------------------------------
def extrair_grade_e_transporte(esm):
    """Para cada NPC com destinos de transporte (DODT/DNAM), resolve a origem e os destinos."""
    grade, npcs, refs_npc = {}, [], collections.defaultdict(list)
    for rt, subs in esm.registros():
        if rt not in ("CELL", "NPC_"):
            continue
        d = campos(subs)
        if rt == "CELL":
            flags, gx, gy = struct.unpack_from("<iii", d["DATA"][0], 0)
            nm = zs(d["NAME"][0]) if d["NAME"] else ""
            rg = zs(d["RGNN"][0]) if d["RGNN"] else ""
            if not flags & 1:
                grade[(gx, gy)] = nm or rg
            cname = nm if flags & 1 else (nm or f"{rg}[{gx},{gy}]")
            for n in [zs(v).lower() for k, v in subs if k == "NAME"][1:]:
                refs_npc[n].append(cname)
        else:
            dod = [struct.unpack_from("<3f", v, 0) for v in d["DODT"]]
            if dod:
                npcs.append(
                    (
                        zs(d["NAME"][0]).lower(),
                        zs(d["FNAM"][0]) if d["FNAM"] else "",
                        zs(d["CNAM"][0]) if d["CNAM"] else "",
                        dod,
                        [zs(x) for x in d["DNAM"]],
                    )
                )

    def lugar(p):
        g = (math.floor(p[0] / CELULA), math.floor(p[1] / CELULA))
        return grade.get(g, f"?{g}")

    linhas = []
    for nid, nome, classe, dod, dn in npcs:
        if nid.startswith("todd"):  # personagem de teste
            continue
        origem = (refs_npc.get(nid) or ["?"])[0]
        destinos = dn if dn else [lugar(p) for p in dod]
        linhas.append(
            {
                "classe": classe,
                "npc": nome,
                "id": nid,
                "origem": origem,
                "destinos": destinos,
            }
        )
    return linhas


LOCAIS_DE_REFERENCIA = [
    "Seyda Neen",
    "Balmora",
    "Vivec",
    "Pelagiad",
    "Caldera",
    "Ald-ruhn",
    "Maar Gan",
    "Suran",
    "Molag Mar",
    "Sadrith Mora",
    "Gnisis",
    "Ghostgate",
]


def distancias_monte_vermelho(
    esm, locais=LOCAIS_DE_REFERENCIA, regiao="Red Mountain Region"
):
    """Distância, em células, de cada local ao ponto mais próximo e ao centróide da região vulcânica."""
    regiao_da_celula, nomeadas = {}, {}
    for rt, subs in esm.registros():
        if rt != "CELL":
            continue
        d = campos(subs)
        f, gx, gy = struct.unpack_from("<iii", d["DATA"][0], 0)
        if f & 1:
            continue
        regiao_da_celula[(gx, gy)] = zs(d["RGNN"][0]) if d["RGNN"] else ""
        n = zs(d["NAME"][0]) if d["NAME"] else ""
        if n:
            nomeadas.setdefault(n, []).append((gx, gy))
    rm = [c for c, r in regiao_da_celula.items() if r == regiao]
    if not rm:
        raise ValueError(f'Região "{regiao}" não encontrada.')
    cx, cy = sum(c[0] for c in rm) / len(rm), sum(c[1] for c in rm) / len(rm)
    linhas = []
    for t in locais:
        if t not in nomeadas:
            linhas.append(
                {
                    "local": t,
                    "celula": None,
                    "ate_celula_mais_proxima": None,
                    "ate_centroide": None,
                }
            )
            continue
        gx, gy = nomeadas[t][0]
        linhas.append(
            {
                "local": t,
                "celula": f"{gx},{gy}",
                "ate_celula_mais_proxima": round(
                    min(math.hypot(gx - a, gy - b) for a, b in rm), 1
                ),
                "ate_centroide": round(math.hypot(gx - cx, gy - cy), 1),
            }
        )
    return {
        "regiao": regiao,
        "celulas_da_regiao": len(rm),
        "centroide": [round(cx, 1), round(cy, 1)],
        "celulas_exteriores": len(regiao_da_celula),
        "locais": linhas,
    }


def contar_placas(esm):
    """Conta placas/postes de sinalização em exteriores e interiores (e braços por região)."""
    tipos = collections.Counter()
    bracos_por_regiao = collections.Counter()
    for rt, subs in esm.registros():
        if rt != "CELL":
            continue
        d = campos(subs)
        flags = struct.unpack_from("<i", d["DATA"][0], 0)[0]
        rg = zs(d["RGNN"][0]) if d["RGNN"] else ""
        for n in [zs(v).lower() for k, v in subs if k == "NAME"][1:]:
            if n.startswith(("furn_de_signpost", "furn_imp_signbase")):
                tipo = "poste"
            elif n.startswith("active_sign"):
                tipo = "braco"
            elif n.startswith("ex_v_sign"):
                tipo = "vivec"
            else:
                continue
            lado = "interior" if flags & 1 else "exterior"
            tipos[f"{tipo}/{lado}"] += 1
            if tipo == "braco" and not flags & 1:
                bracos_por_regiao[rg] += 1
    return {"por_tipo": dict(tipos), "bracos_por_regiao": dict(bracos_por_regiao)}


# ---------------------------------------------------------------------------------------------
# 3. Células com referências (para as capturas de tela) e interiores (repetição estrutural)
# ---------------------------------------------------------------------------------------------
def extrair_celulas_e_referencias(esm):
    """Todas as células com suas referências (id, posição, rotação, escala, portas).

    É a base do roteiro de capturas (`screenshots_tool`)."""
    celulas = []
    for rt, subs in esm.registros():
        if rt != "CELL":
            continue
        c = {"name": "", "grid": None, "region": "", "interior": False, "refs": []}
        cur = None
        for st, sd in subs:
            if st == "NAME" and cur is None:
                c["name"] = zs(sd)
            elif st == "DATA" and cur is None:
                flags, gx, gy = struct.unpack_from("<Iii", sd)
                c["interior"] = bool(flags & 1)
                c["grid"] = None if c["interior"] else [gx, gy]
            elif st == "RGNN":
                c["region"] = zs(sd)
            elif st == "FRMR":
                cur = {"id": "", "pos": None, "rot": None, "scale": 1.0}
                c["refs"].append(cur)
            elif cur is not None:
                if st == "NAME":
                    cur["id"] = zs(sd)
                elif st == "DATA" and len(sd) >= 24:
                    v = struct.unpack_from("<6f", sd)
                    cur["pos"] = [round(x, 1) for x in v[:3]]
                    cur["rot"] = [round(x, 4) for x in v[3:]]
                elif st == "DNAM":
                    cur["door_to"] = zs(sd)
                elif st == "DODT" and len(sd) >= 24:
                    v = struct.unpack_from("<6f", sd)
                    cur["door_dest"] = [round(x, 1) for x in v[:3]]
                elif st == "XSCL":
                    cur["scale"] = round(struct.unpack("<f", sd[:4])[0], 3)
        celulas.append(c)
    return {"cells": celulas}


TIPOS_DE_OBJETO = (
    "STAT",
    "DOOR",
    "CONT",
    "NPC_",
    "CREA",
    "LEVC",
    "LEVI",
    "ACTI",
    "LIGH",
    "MISC",
    "WEAP",
    "ARMO",
    "BOOK",
    "ALCH",
    "INGR",
    "CLOT",
    "APPA",
    "LOCK",
    "PROB",
    "REPA",
)


def extrair_interiores(esm):
    """Células interiores com (id, x, y, z, rz) por referência, mais tipo/modelo/nome de cada objeto."""
    tipo_obj, modelo, nomes, celulas = {}, {}, {}, {}
    for rt, subs in esm.registros():
        if rt == "CELL":
            d = campos(subs)
            if not struct.unpack_from("<i", d["DATA"][0], 0)[0] & 1:
                continue
            cname = zs(d["NAME"][0])
            refs, cur = [], None
            for k, v in subs:
                if k == "FRMR":
                    if cur and cur.get("id"):
                        refs.append(cur)
                    cur = {}
                elif cur is not None and k == "NAME" and "id" not in cur:
                    cur["id"] = zs(v).lower()
                elif cur is not None and k == "DATA" and len(v) == 24:
                    x, y, z, rx, ry, rz = struct.unpack("<6f", v)
                    cur.update(x=x, y=y, z=z, rz=rz)
            if cur and cur.get("id"):
                refs.append(cur)
            celulas[cname] = refs
        elif rt in TIPOS_DE_OBJETO:
            d = campos(subs)
            if not d["NAME"]:
                continue
            oid = zs(d["NAME"][0]).lower()
            tipo_obj[oid] = rt
            if d["MODL"]:
                modelo[oid] = zs(d["MODL"][0]).lower()
            if d["FNAM"]:
                nomes[oid] = zs(d["FNAM"][0])
    return {"cells": celulas, "objtype": tipo_obj, "model": modelo, "names": nomes}


_KITS_DE_CAVERNA = {
    "cave": "cave",
    "cavern": "cave",
    "mold": "mold",
    "moldcave": "mold",
    "moldboulder": "mold",
    "lava": "lava",
    "lavacave": "lava",
    "lavaboulder": "lava",
    "mud": "mud",
    "mudcave": "mud",
    "mudboulder": "mud",
    "bonecave": "bone",
    "boneboulder": "bone",
    "pycave": "py",
    "pyboulder": "py",
}


def analisar_repeticao(interiores):
    """Mede a repetição estrutural em cavernas e túmulos ancestrais (kits de peças de arquitetura)."""
    cells, ot = interiores["cells"], interiores["objtype"]

    def fam(i):
        m = re.match(r"in_([a-z]+)", i)
        return m.group(1) if m else None

    def arch(refs):
        return [
            r
            for r in refs
            if ot.get(r["id"]) == "STAT" and r["id"].startswith("in_") and "x" in r
        ]

    def lugar(c):
        return c.split(",")[0].strip()

    sel = {}
    for c, refs in cells.items():
        a = arch(refs)
        if len(a) < 10:
            continue
        if "ancestral tomb" in c.lower():
            sel[c] = ("tumulo", "velothi", a)
            continue
        kits = collections.Counter(
            _KITS_DE_CAVERNA[fam(r["id"])]
            for r in a
            if fam(r["id"]) in _KITS_DE_CAVERNA
        )
        if sum(kits.values()) / len(a) >= 0.6:
            sel[c] = ("caverna", kits.most_common(1)[0][0], a)

    def sobreposicao(a, b):  # alinhamento de planta por votação de translação
        ia, ib = collections.defaultdict(list), collections.defaultdict(list)
        for r in a:
            ia[r["id"]].append((r["x"], r["y"], r["z"]))
        for r in b:
            ib[r["id"]].append((r["x"], r["y"], r["z"]))
        # o desempate pelo id torna o resultado reprodutível (set() não tem ordem fixa entre execuções)
        comuns = sorted(set(ia) & set(ib), key=lambda k: (len(ia[k]) * len(ib[k]), k))[
            :6
        ]
        votos = collections.Counter()
        for k in comuns:
            for p in ia[k][:40]:
                for q in ib[k][:40]:
                    votos[
                        (
                            round((q[0] - p[0]) / 32),
                            round((q[1] - p[1]) / 32),
                            round((q[2] - p[2]) / 32),
                        )
                    ] += 1
        if not votos:
            return 0.0
        melhor = 0
        for (dx, dy, dz), _ in votos.most_common(3):
            dx, dy, dz = dx * 32, dy * 32, dz * 32
            m = 0
            for k, ps in ia.items():
                qs = ib.get(k)
                if not qs:
                    continue
                for p in ps:
                    if any(
                        abs(q[0] - p[0] - dx) < 48
                        and abs(q[1] - p[1] - dy) < 48
                        and abs(q[2] - p[2] - dz) < 48
                        for q in qs
                    ):
                        m += 1
            melhor = max(melhor, m)
        return melhor / min(len(a), len(b))

    def jaccard(a, b):
        sa, sb = {r["id"] for r in a}, {r["id"] for r in b}
        return len(sa & sb) / len(sa | sb)

    res = {}
    ov = {}  # (a, b) -> sobreposição de planta, para os pares com Jaccard > 0,3
    for tipo in ("caverna", "tumulo"):
        nomes = [c for c, v in sel.items() if v[0] == tipo]
        por_kit = collections.Counter(sel[c][1] for c in nomes)
        tamanhos = [len(sel[c][2]) for c in nomes]
        distintas = [len({r["id"] for r in sel[c][2]}) for c in nomes]
        pares, dup = [], []
        for x, y in itertools.combinations(nomes, 2):
            if sel[x][1] != sel[y][1] or lugar(x) == lugar(y):
                continue
            j = jaccard(sel[x][2], sel[y][2])
            o = sobreposicao(sel[x][2], sel[y][2]) if j > 0.3 else 0.0
            if j > 0.3:
                ov[(x, y)] = o
            pares.append((j, o))
            if o >= 0.5:
                dup.append((x, y, round(o, 2)))
        res[tipo] = dict(
            n_cells=len(nomes),
            n_places=len({lugar(c) for c in nomes}),
            kits=dict(por_kit),
            pieces_median=statistics.median(tamanhos) if tamanhos else None,
            pieces_min=min(tamanhos, default=None),
            pieces_max=max(tamanhos, default=None),
            distinct_median=statistics.median(distintas) if distintas else None,
            jaccard_median=(
                round(statistics.median(p[0] for p in pares), 3) if pares else None
            ),
            n_pairs=len(pares),
            dup_pairs=len(dup),
            dup_examples=sorted(dup, key=lambda t: -t[2])[:15],
            cells_in_dup=len({c for d in dup for c in d[:2]}),
        )

    # conteúdo: NPCs nomeados, criaturas fixas e listas aleatórias (LEVC/LEVI)
    uso = collections.defaultdict(set)
    for c, refs in cells.items():
        for r in refs:
            uso[r["id"]].add(lugar(c))
    for tipo in ("caverna", "tumulo"):
        lugares = collections.defaultdict(list)
        for c, v in sel.items():
            if v[0] == tipo:
                lugares[lugar(c)].extend(cells[c])
        npc = lev_c = crea = lev_i = unicos = com_npc = com_unico = 0
        for p, refs in lugares.items():
            n = sum(1 for r in refs if ot.get(r["id"]) == "NPC_")
            u = sum(
                1
                for r in refs
                if ot.get(r["id"]) in ("NPC_", "WEAP", "ARMO", "BOOK", "CLOT", "MISC")
                and len(uso[r["id"]]) == 1
            )
            npc += n
            unicos += u
            lev_c += sum(1 for r in refs if ot.get(r["id"]) == "LEVC")
            crea += sum(1 for r in refs if ot.get(r["id"]) == "CREA")
            lev_i += sum(1 for r in refs if ot.get(r["id"]) == "LEVI")
            com_npc += n > 0
            com_unico += u > 0
        res[tipo].update(
            places=len(lugares),
            npc_refs=npc,
            crea_refs=crea,
            levc_refs=lev_c,
            levi_refs=lev_i,
            places_with_npc=com_npc,
            places_with_unique=com_unico,
            unique_refs=unicos,
        )

    # tabela célula a célula: maior sobreposição com outro local e grupos de planta quase idêntica
    melhor = {}
    for (x, y), o in ov.items():
        for a, b in ((x, y), (y, x)):
            if o > melhor.get(a, (0, ""))[0]:
                melhor[a] = (o, b)
    vizinhos = collections.defaultdict(
        set
    )  # túmulos com planta quase idêntica (sobreposição ajustada >= 0,8)
    for (x, y), o in ov.items():
        if sel[x][0] == "tumulo" and o >= 0.5:
            lx, ly = len(sel[x][2]), len(sel[y][2])
            if o * min(lx, ly) / max(lx, ly) >= 0.8:
                vizinhos[x].add(y)
                vizinhos[y].add(x)
    grupo, vistos, gid = {}, set(), 0
    for n in sorted(vizinhos):
        if n in vistos:
            continue
        gid += 1
        pilha = [n]
        while pilha:
            u = pilha.pop()
            if u in vistos:
                continue
            vistos.add(u)
            grupo[u] = f"T{gid:02d}"
            pilha.extend(vizinhos[u] - vistos)
    tabela = []
    for c in sorted(sel, key=lambda c: (sel[c][0], sel[c][1], c)):
        tipo, kit, a = sel[c]
        o, b = melhor.get(c, (0, ""))
        tabela.append(
            {
                "celula": c,
                "tipo": "Caverna" if tipo == "caverna" else "Túmulo ancestral",
                "kit": kit,
                "pecas": len(a),
                "pecas_distintas": len({r["id"] for r in a}),
                "maior_sobreposicao": round(o, 2),
                "local_mais_parecido": b,
                "grupo": grupo.get(c, ""),
            }
        )
    return res, tabela
