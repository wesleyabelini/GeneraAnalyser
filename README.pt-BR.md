# GeneraAnalyser — navegador local de genômica pessoal

[English](README.md) · **Português**

Visualização, anotação clínica e estudo de dados de **microarranjo** (genotipagem por chip, GRCh37/hg19) de uma
família: você, seu pai e sua mãe. Tudo roda **100% offline** na sua máquina.

> **Não é um dispositivo médico.** O app é uma ferramenta educacional e exploratória. Microarranjos têm alta taxa de
> falso-positivo para variantes raras (Weedon et al., *BMJ* 2021). Nenhum resultado serve para diagnóstico: confirme
> qualquer achado com um exame clínico e um profissional de genética.

## Privacidade

- Os genótipos **nunca saem da máquina**. O servidor escuta só em `127.0.0.1`, o frontend não usa CDN nem telemetria, e
  o LLM local (Ollama) só é aceito em endereço de loopback (`backend/llm.py` recusa outros).
- A internet é usada uma única vez, por `backend/download_refs.py`, para baixar bases **públicas** (ClinVar, RefSeq,
  cytoBand, PharmGKB). Nenhum dado seu é enviado.
- `gen/` (seus arquivos) e `data/` (banco gerado) estão no `.gitignore`, junto com qualquer `.csv`, `.vcf` ou `.db`.
- `tools/check_privacy.py` bloqueia commits com dados genéticos, saídas de notebook, caminhos pessoais ou termos que você
  listar em `.privacy-terms`. Ele roda no GitHub Actions a cada push; instale também como hook local (ver abaixo).

## Funcionalidades

| aba | o que mostra |
|---|---|
| Visão geral | ideograma com as variantes de cada pessoa, call rate, sexo inferido, chip |
| Neuro / Alzheimer precoce | auditoria de PSEN1, APP, PSEN2 e APOE: cobertura do chip, pontos cegos, haplótipo APOE |
| Farmacogenômica | anotações clínicas PharmGKB (níveis 1A–2B) com o texto do genótipo de cada pessoa |
| Metabolismo, Características | painéis de marcadores (YAML) com nível de evidência e interpretação por número de cópias |
| Genes clínicos | ACMG SF v3.3 (84 genes) e portador de doenças recessivas: cobertura e status por pessoa |
| ClinVar | todas as variantes anotadas, com busca, filtros e QC por chamada |
| Herança | origem de cada alelo (pai/mãe), QC de duplas e trio, erros mendelianos |
| Chat | perguntas a um LLM local, com contexto montado a partir do seu banco (RAG local) |
| Aprender | passo a passo dos cálculos, glossário, console SQL somente leitura e 16 exercícios |

A interface está disponível em **português e inglês**: use o seletor PT/EN na barra superior (a escolha fica salva no
navegador; na primeira visita, vale o idioma do navegador). Painéis, notas, passo a passo, exercícios e respostas do LLM
seguem o idioma escolhido.

## Requisitos

- Python 3.10+ (no Windows, o launcher `py`; no Linux/macOS, troque `py` por `python3`)
- Node.js 18+ (para compilar o frontend)
- Opcional: [Ollama](https://ollama.com) com um modelo de até ~8B parâmetros para o chat

## Seus arquivos

Coloque os CSVs de genotipagem em `gen/` com estes nomes:

| arquivo | quem | obrigatório |
|---|---|---|
| `gen/me.csv` | você (o probando; o "filho" da interface) | sim |
| `gen/father.csv` | seu pai | pelo menos um dos genitores |
| `gen/mother.csv` | sua mãe | pelo menos um dos genitores |

Formato esperado (exportação da Genera; coordenadas GRCh37):

```
RSID,CHROMOSOME,POSITION,RESULT
rs123,1,123456,AG          (linha fictícia, só para mostrar o formato)
```

Os IDs de sonda Affymetrix/Axiom (`Affx-…`) e Illumina (`ilmnseq_rs…`) são normalizados para rsID, e cada pessoa pode
ter sido genotipada num chip diferente. Outros formatos (23andMe, AncestryDNA, VCF) ainda não são suportados (ver
[docs/ROADMAP.md](docs/ROADMAP.md)).

Com só um genitor (duo), a origem de um alelo sai por exclusão, e muitos locos ficam "ambíguos". Com o **trio**, a origem
é resolvida sempre que pelo menos um genitor é homozigoto, e o QC passa a mostrar o erro mendeliano, a concordância do X
e da mitocôndria com a mãe e os candidatos *de novo* (num chip, quase sempre erro de genotipagem).

## Como rodar

Windows, tudo de uma vez:

```powershell
.\start.ps1      # baixa as referências, processa os genomas e compila o frontend (só o que faltar); abre http://127.0.0.1:8000
```

Passo a passo (qualquer sistema):

```powershell
py -m pip install -r backend\requirements.txt
py backend\download_refs.py        # ClinVar GRCh37, RefSeq hg19, cytoBand, PharmGKB (~210 MB, uma vez)
py backend\process_genome.py       # gera data\genome.db (~1 min)
cd frontend; npm install; npm run build; cd ..
py -m uvicorn server:app --app-dir backend --host 127.0.0.1 --port 8000
```

Caminhos diferentes: `py backend\process_genome.py --father X.csv --mother Y.csv --me Z.csv --db saida.db`.
O `start.ps1` reprocessa sozinho quando um CSV de `gen/` ou um painel YAML é mais novo que o banco.

LLM: `ollama pull <modelo>`; escolha o modelo na barra superior ou pelas variáveis `LLM_MODEL` e `OLLAMA_URL` (só loopback).

Frontend com hot reload: `cd frontend; npm run dev` → http://127.0.0.1:5173 (proxy `/api` → :8000).

## Painéis temáticos (`panels/*.yaml`)

As abas Metabolismo, Características e Genes clínicos são geradas a partir de arquivos YAML: criar um painel novo é
escrever um arquivo, sem programar.

- `kind: markers`: SNPs com alelo de efeito (fita + do GRCh37), nível de evidência (`forte`/`moderada`/`fraca`) e um texto
  para 0, 1 e 2 cópias. SNPs palindrômicos (A/T, C/G) são recusados, a menos que o marcador declare `palindrome_ok: true`.
- `kind: genes`: genes auditados (sondas do chip, variantes P/LP do ClinVar cobertas e status por pessoa: "a confirmar",
  "portador", "só artefatos", "nada detectado"), com a regra de relato de cada gene.
- Cada texto aceita a tradução em inglês num campo irmão com o sufixo `_en` (`title_en`, `name_en`, `interp_en`,
  `condition_en`…). O validador lista os textos que ainda não têm tradução.

```powershell
py backend\panel_defs.py      # valida os YAML e mostra um resumo
```

## Trilha de aprendizado

O app também é material de estudo de bioinformática:

- **Como chegamos aqui**: no detalhe de cada variante, o cálculo passo a passo (da linha bruta do CSV à dosagem, herança e
  QC), com o código-fonte da função do pipeline que fez cada passo.
- **Glossário**: com o modo estudo ligado, termos sublinhados mostram a definição e a fonte oficial.
- **Console SQL**: consultas somente leitura sobre o `genome.db`, com 16 exercícios corrigidos automaticamente.
- **Notebooks** (`notebooks/`): refazem os painéis com pandas.

```powershell
py -m pip install -r notebooks\requirements.txt
py -m jupyter lab notebooks
```

As saídas dos notebooks mostram os seus genótipos. Limpe antes de commitar
(`py -m jupyter nbconvert --clear-output --inplace notebooks\*.ipynb`); a verificação de privacidade bloqueia se esquecer.

## Contribuindo sem vazar dados

```powershell
py tools\check_privacy.py --install-hook   # uma vez por clone: roda a verificação antes de cada commit
copy .privacy-terms.example .privacy-terms # opcional: nomes, e-mails e resultados que nunca podem ir para o git
py tools\check_privacy.py                  # verificação manual do que está no índice
```

Antes do primeiro push, confira `git status`: `gen/`, `data/` e `CLAUDE.md` não podem aparecer. Um dado que entra num
commit fica no histórico mesmo depois de apagado.

## Estrutura

```
gen/                      me.csv + father.csv e/ou mother.csv (entradas; fora do git)
data/                     refs/ (bases públicas baixadas) e genome.db (SQLite gerado); fora do git
backend/
  download_refs.py        download único das referências públicas
  process_genome.py       pipeline: parser, ClinVar, auditoria EOAD, herança, PGx, painéis, QC
  panels.py, panel_defs.py   coordenadas EOAD/APOE; carga e validação dos painéis YAML
  schema.sql              schema do SQLite
  llm.py                  wrapper do Ollama (streaming, prompts, só loopback)
  server.py               API FastAPI + RAG local + serve o frontend
  learn.py, exercises.py  trilha de aprendizado: passo a passo, console SQL, exercícios
panels/                   painéis YAML
notebooks/                notebooks didáticos (versionados sem saídas)
tools/check_privacy.py    verificação de privacidade (hook local + GitHub Actions)
frontend/src/             React 18 + Vite + Tailwind 4 + TypeScript
docs/ROADMAP.md           plano de evolução
```

## Banco de dados (`data/genome.db`)

| tabela | conteúdo |
|---|---|
| `samples` | chip, call rate, sexo inferido, estatísticas |
| `genotypes` | todos os genótipos brutos |
| `variants` | sondas com anotação ClinVar relevante + genes EOAD; genótipo, dosagem e QC de cada pessoa (`pai_*`, `mae_*`, `filho_*`; NULL para quem não foi carregado) e origem do alelo |
| `variants_fts` | busca textual (gene, condição, consequência) |
| `pgx` | anotações PharmGKB com o texto do genótipo de cada pessoa |
| `panels`, `panel_markers`, `panel_genes` | painéis YAML |
| `reports` | JSON da auditoria EOAD e do QC hereditário |
| `genes`, `cytobands` | RefSeq hg19 e bandas para o ideograma |

Internamente, as pessoas são identificadas por `pai`, `mae` e `filho` (colunas e API); os nomes em inglês valem para os
arquivos de entrada e as opções de linha de comando.

## Decisões e ressalvas

- **QC por chamada** (`confiável` / `confirmar` / `artefato provável`): são marcados como artefato os homozigotos para
  variantes P/LP raras, indels raros (a codificação `I`/`D` do chip é inconsistente), heterozigose em X fora da PAR num
  indivíduo XY, inconsistência mendeliana e alelo fora do REF/ALT. Ficam ocultos por padrão ("mostrar artefatos").
- **APOE** depende de rs429358 e rs7412, que nem todo chip mede. Quando faltam, o app mostra o que dá para concluir a
  partir dos genitores.
- **Pontos cegos**: a cobertura de um microarranjo em genes como PSEN1/APP/PSEN2 é mínima. Para investigar Alzheimer
  familiar precoce, o exame indicado é o sequenciamento clínico, com aconselhamento genético.

## Fontes de dados

ClinVar (NCBI), RefSeq e cytoBand (UCSC, hg19), PharmGKB/ClinPGx (CC BY-SA 4.0), ACMG SF v3.3 (Miller et al., *Genet Med*
2023). Cada base tem sua própria licença; elas são baixadas pelo usuário e não são redistribuídas aqui.

## Licença

[MIT](LICENSE).
