# Extrator de dados do Morrowind.esm

Este script foi utilizado na análise documental da leitura de jogo do TCC *Habilidades espaciais e experiência do usuário: uma leitura de Morrowind pelos cinco planos de Garrett e pelas leis e princípios de Thorndike* (Bacharelado em Design Digital, Universidade Federal do Ceará, Campus Quixadá, 2026).

A leitura de jogo combinou a observação direta do jogo, examinado enquanto era jogado, e a análise documental do diário, dos diálogos e dos demais dados do arquivo de dados. O script cobre apenas essa segunda parte: não substitui a observação direta nem produz as capturas de tela.

Os scripts abrem o arquivo `Morrowind.esm` da versão original do jogo e extraem, sem alterá-lo, os dados que sustentam a análise: entradas do diário, diálogos, rotas de transporte, regiões, placas de sinalização, células e repetição estrutural de cavernas e túmulos. Não é necessário abrir o Construction Set.

> Projeto independente, sem vínculo com a Bethesda Softworks ou a ZeniMax. *The Elder Scrolls* e *Morrowind* são marcas de seus titulares. **Este repositório não contém arquivos nem textos do jogo**: você precisa ter a sua própria cópia do `Morrowind.esm`.

## Requisitos

- Python 3.9 ou mais novo (testado no 3.12) com Tkinter (já vem no instalador do python.org para Windows)
- `openpyxl`, somente para gerar a planilha de codificação: `pip install -r requirements.txt`
- Uma cópia do `Morrowind.esm` (Steam, GOG ou disco original). O programa procura nos caminhos mais comuns em que o jogo é instalado.

## Como baixar os scripts

1. Na página do repositório no GitHub, clique no botão verde **Code**.
2. Clique em **Download ZIP**.
3. Extraia o arquivo `.zip` em uma pasta de sua escolha.
4. Abra um terminal nessa pasta e siga as instruções de uso abaixo.

## Como usar a ferramenta

**Interface gráfica** (a forma mais simples)

```
python interface.py
```

Na versão do Windows, também dá para dar dois cliques em `abrir_interface.bat`. Escolha o `Morrowind.esm`, a pasta de saída, marque o que quer extrair e clique em **Extrair**. O progresso e um resumo de cada passo aparecem na janela.

**Linha de comando**

```
python extrair.py --esm "C:\...\Morrowind\Data Files\Morrowind.esm" --saida saida
python extrair.py --esm Morrowind.esm --saida saida --passos diario,entradas,codificacao
python extrair.py --listar
```

Tudo roda em cerca de 30 segundos.

## O que cada passo gera

| Passo | Arquivo(s) | Conteúdo |
|---|---|---|
| `diario` | `diario_e_dados.json` | Todas as missões e entradas de diário (registros DIAL/INFO tipo Journal), tópicos de direção, destinos de transporte, regiões/clima, feitiços de teletransporte e placas |
| `topicos` | `topicos_de_dialogo.json` | Todas as falas de tópico com personagem e célula-filtro |
| `entradas` | `missao_principal_entradas.tsv` | As 362 entradas do diário da missão principal (IDs A1_, A2_, B1_–B8_, C0_–C3_ e CX_), numeradas na ordem usada pelos critérios |
| `codificacao` | `codificacao_diario_e_dialogos.xlsx` | Planilha com o código de cada entrada (ROTA, REF, PER, NOM, VAR, SD), resumo e diálogos “specific place”; a coluna *Validação do pesquisador* fica em branco |
| `transporte` | `transporte.csv` | Quem oferece transporte (barqueiros, guias da guilda, etc.), de onde e para onde |
| `distancias` | `distancias_monte_vermelho.csv/.json` | Distância, em células, de cada cidade até a região de Red Mountain |
| `placas` | `placas_de_sinalizacao.json` | Contagem de postes e braços de placa, em exteriores e interiores |
| `repeticao` | `repeticao_estrutural.json`, `cavernas_e_tumulos.csv` | Repetição de peças e de plantas em cavernas e túmulos ancestrais |
| `celulas` | `esm_cells.json` | Células e referências (posição, rotação, portas), base do roteiro de capturas de tela |

Uma célula exterior tem 8.192 unidades de jogo por lado (cerca de 116 metros; UESP, *Morrowind Mod: Mod Maker's Manual*).

## Ordem de uso (seção 2.1.1 do TCC)

1. O `.esm` é carregado e percorrido registro a registro (`morrowind_esm.Esm`).
2. As entradas do diário da missão principal são selecionadas pelos prefixos de ID (`entradas_missao_principal`).
3. Cada entrada recebe um código conforme os critérios do Apêndice B. **A classificação é julgamento da pesquisadora** e fica em `criterios.py`, separada do código de extração; o script só aplica o que está lá e conta o resultado.
4. Os demais dados (diálogos, transporte, distâncias, placas, repetição) são extraídos e conferidos com as entradas.

A matriz de análise do trabalho não depende do script: ele só acelera a coleta de dados e a contagem.

## Estrutura do Script

```
morrowind_esm.py   leitor do formato TES3 e funções de extração
criterios.py       critérios e códigos atribuídos às entradas do diário
pipeline.py        passos (leem o .esm e gravam os arquivos)
extrair.py         linha de comando
interface.py       interface gráfica (Tkinter)
```

## Cuidados sobre o Projeto

- Os arquivos gerados contêm texto do jogo (diário e diálogos), que pertence à Bethesda. Use-os na sua pesquisa; não os publique.
- O resultado é determinístico: rodar duas vezes sobre o mesmo `.esm` gera os mesmos arquivos.
- Testado com o `Morrowind.esm` da versão original (79,8 MB, instalação padrão da Bethesda). Outras edições ou *plugins* podem mudar as contagens.

## Como citar

BARROS, Lucas de Castro Viana. *Extrator de dados do Morrowind.esm*. 2026. Disponível em: `<URL do repositório>`. Acesso em: `<data>`.

## Licença

MIT (veja `LICENSE`). A licença vale só para o código; ela não se estende ao conteúdo do jogo.
# extrator-morrowind
