"""Interface gráfica (Tkinter) da extração: escolha o Morrowind.esm, a pasta de saída e os passos.

Uso: python interface.py   (ou dar dois cliques em abrir_interface.bat no Windows)
"""

import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import pipeline

CAMINHOS_COMUNS = [
    r"C:\Program Files (x86)\Steam\steamapps\common\Morrowind\Data Files\Morrowind.esm",
    r"C:\Program Files (x86)\Bethesda Softworks\Morrowind\Data Files\Morrowind.esm",
    r"D:\Program Files (x86)\Bethesda Softworks\Morrowind\Data Files\Morrowind.esm",
    r"C:\GOG Games\Morrowind\Data Files\Morrowind.esm",
    r"C:\Program Files (x86)\GOG Galaxy\Games\Morrowind\Data Files\Morrowind.esm",
    r"D:\SteamLibrary\steamapps\common\Morrowind\Data Files\Morrowind.esm",
]


def achar_esm():
    for c in CAMINHOS_COMUNS:
        if os.path.isfile(c):
            return c
    return ""


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Extrator de dados do Morrowind.esm")
        self.minsize(760, 560)
        self.fila = queue.Queue()
        self.rodando = False
        pasta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "saida")
        self.var_esm = tk.StringVar(value=achar_esm())
        self.var_saida = tk.StringVar(value=pasta)
        self.vars_passos = {
            pid: tk.BooleanVar(value=True) for pid, _, _ in pipeline.PASSOS
        }

        frm = ttk.Frame(self, padding=12)
        frm.pack(fill="both", expand=True)
        frm.columnconfigure(1, weight=1)
        frm.rowconfigure(5, weight=1)

        ttk.Label(frm, text="Arquivo Morrowind.esm").grid(row=0, column=0, sticky="w")
        ttk.Entry(frm, textvariable=self.var_esm).grid(
            row=0, column=1, sticky="ew", padx=6
        )
        ttk.Button(frm, text="Procurar…", command=self.escolher_esm).grid(
            row=0, column=2
        )
        ttk.Label(frm, text="Pasta de saída").grid(
            row=1, column=0, sticky="w", pady=(6, 0)
        )
        ttk.Entry(frm, textvariable=self.var_saida).grid(
            row=1, column=1, sticky="ew", padx=6, pady=(6, 0)
        )
        ttk.Button(frm, text="Procurar…", command=self.escolher_saida).grid(
            row=1, column=2, pady=(6, 0)
        )

        box = ttk.LabelFrame(frm, text="O que extrair", padding=8)
        box.grid(row=2, column=0, columnspan=3, sticky="ew", pady=10)
        for i, (pid, desc, _) in enumerate(pipeline.PASSOS):
            ttk.Checkbutton(box, text=desc, variable=self.vars_passos[pid]).grid(
                row=i, column=0, sticky="w"
            )
        botoes = ttk.Frame(box)
        botoes.grid(row=0, column=1, rowspan=3, sticky="ne", padx=(20, 0))
        box.columnconfigure(0, weight=1)
        ttk.Button(botoes, text="Marcar todos", command=lambda: self.marcar(True)).pack(
            fill="x"
        )
        ttk.Button(
            botoes, text="Desmarcar todos", command=lambda: self.marcar(False)
        ).pack(fill="x", pady=4)

        acao = ttk.Frame(frm)
        acao.grid(row=3, column=0, columnspan=3, sticky="ew")
        acao.columnconfigure(1, weight=1)
        self.btn = ttk.Button(acao, text="Extrair", command=self.iniciar)
        self.btn.grid(row=0, column=0)
        self.barra = ttk.Progressbar(acao, mode="determinate")
        self.barra.grid(row=0, column=1, sticky="ew", padx=10)
        ttk.Button(acao, text="Abrir pasta de saída", command=self.abrir_saida).grid(
            row=0, column=2
        )

        ttk.Label(
            frm,
            text="O .esm é aberto somente para leitura. Os arquivos gerados contêm texto do jogo "
            "(Bethesda): use na pesquisa, não publique.",
            foreground="#555",
        ).grid(row=4, column=0, columnspan=3, sticky="w", pady=(8, 4))
        self.log = tk.Text(frm, height=12, wrap="word", state="disabled")
        self.log.grid(row=5, column=0, columnspan=3, sticky="nsew")
        sb = ttk.Scrollbar(frm, command=self.log.yview)
        sb.grid(row=5, column=3, sticky="ns")
        self.log["yscrollcommand"] = sb.set
        self.after(100, self.processar_fila)

    # --- utilidades da interface
    def marcar(self, v):
        for x in self.vars_passos.values():
            x.set(v)

    def escolher_esm(self):
        c = filedialog.askopenfilename(
            title="Selecione o Morrowind.esm",
            filetypes=[("Morrowind", "*.esm"), ("Todos os arquivos", "*.*")],
        )
        if c:
            self.var_esm.set(os.path.normpath(c))

    def escolher_saida(self):
        c = filedialog.askdirectory(title="Pasta de saída")
        if c:
            self.var_saida.set(os.path.normpath(c))

    def abrir_saida(self):
        p = self.var_saida.get()
        if os.path.isdir(p):
            os.startfile(p)
        else:
            messagebox.showinfo(
                "Pasta de saída", "A pasta ainda não existe. Rode a extração primeiro."
            )

    def escrever(self, texto):
        self.log["state"] = "normal"
        self.log.insert("end", texto + "\n")
        self.log.see("end")
        self.log["state"] = "disabled"

    # --- execução em segundo plano
    def iniciar(self):
        if self.rodando:
            return
        passos = [pid for pid, v in self.vars_passos.items() if v.get()]
        if not passos:
            messagebox.showwarning("Extrair", "Marque pelo menos um item.")
            return
        esm, saida = self.var_esm.get().strip(), self.var_saida.get().strip()
        if not os.path.isfile(esm):
            messagebox.showwarning("Extrair", "Selecione o arquivo Morrowind.esm.")
            return
        self.rodando = True
        self.btn["state"] = "disabled"
        self.barra["value"] = 0
        self.escrever("— início —")
        threading.Thread(
            target=self.trabalho, args=(esm, saida, passos), daemon=True
        ).start()

    def trabalho(self, esm, saida, passos):
        try:
            pipeline.executar(
                esm,
                saida,
                passos,
                log=lambda m: self.fila.put(("log", m)),
                progresso=lambda i, n: self.fila.put(("prog", 100 * i / n)),
            )
            self.fila.put(("fim", None))
        except Exception as e:  # mostra o erro na interface em vez de fechar
            self.fila.put(("erro", f"{type(e).__name__}: {e}"))

    def processar_fila(self):
        try:
            while True:
                tipo, v = self.fila.get_nowait()
                if tipo == "log":
                    self.escrever(v)
                elif tipo == "prog":
                    self.barra["value"] = v
                else:
                    self.rodando = False
                    self.btn["state"] = "normal"
                    if tipo == "erro":
                        self.escrever("ERRO: " + v)
                        messagebox.showerror("Extrair", v)
        except queue.Empty:
            pass
        self.after(100, self.processar_fila)


def abrir():
    try:
        from ctypes import windll

        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    App().mainloop()


if __name__ == "__main__":
    abrir()
