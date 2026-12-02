"""Linha de comando da extração.

Exemplos:
    python extrair.py --esm "C:\\...\\Data Files\\Morrowind.esm" --saida saida
    python extrair.py --esm Morrowind.esm --saida saida --passos diario,entradas,codificacao
    python extrair.py --listar
Sem argumentos, abre a interface gráfica.
"""

import argparse
import sys

import pipeline


def main():
    for s in (sys.stdout, sys.stderr):  # acentos corretos no console do Windows
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(
        description="Extrai dados do Morrowind.esm (somente leitura) para a leitura documental do TCC."
    )
    ap.add_argument("--esm", help="caminho do Morrowind.esm")
    ap.add_argument(
        "--saida",
        default="saida",
        help="pasta onde gravar os resultados (padrão: ./saida)",
    )
    ap.add_argument(
        "--passos", default="todos", help="lista separada por vírgulas (padrão: todos)"
    )
    ap.add_argument("--listar", action="store_true", help="lista os passos disponíveis")
    a = ap.parse_args()
    if a.listar:
        for pid, desc, _ in pipeline.PASSOS:
            print(f"{pid:12s} {desc}")
        return 0
    if not a.esm:
        import interface

        interface.abrir()
        return 0
    passos = (
        None
        if a.passos == "todos"
        else [p.strip() for p in a.passos.split(",") if p.strip()]
    )
    try:
        pipeline.executar(a.esm, a.saida, passos)
    except (FileNotFoundError, ValueError, RuntimeError) as e:
        print("Erro:", e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
