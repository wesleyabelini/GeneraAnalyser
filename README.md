# GeneraAnalyser — Navegador de Genômica Pessoal Local

Visualização, exploração clínica e anotação de dados de microarranjo de uma família (Pai, Mãe e Filho), **100% offline**.
Os genótipos nunca saem da máquina: o servidor escuta só em `127.0.0.1` e o LLM é acessado só via loopback
(`llm.py` recusa URLs que não sejam locais). A internet só é usada uma vez, para baixar bases públicas.

## Como rodar

```powershell
.\start.ps1          # faz tudo na 1ª vez e abre http://127.0.0.1:8000
```

Ou passo a passo:

```powershell
py -m pip install -r backend\requirements.txt
py backend\download_refs.py        # ClinVar GRCh37, RefSeq hg19, cytoBand, PharmGKB (~210 MB, uma vez)
py backend\process_genome.py       # gera data\genome.db (~1 min)
cd frontend; npm install; npm run build; cd ..
py -m uvicorn server:app --app-dir backend --host 127.0.0.1 --port 8000
```

### Família: pai, mãe e filho

O filho é obrigatório; cada genitor é opcional. Coloque os CSVs da Genera em `gen/` com estes nomes:

| arquivo | papel |
|---|---|
| `gen/filho.csv` | probando (obrigatório) |
| `gen/pai.csv` | pai (opcional) |
| `gen/mae.csv` | mãe (opcional) |

Com só um genitor (duo), a origem de um alelo do filho sai por exclusão e muitos locos ficam "ambíguos". Com o
**trio**, a origem é resolvida sempre que pelo menos um genitor é homozigoto, e o QC passa a mostrar o erro mendeliano
do trio, a concordância do X e da mitocôndria com a mãe e os candidatos *de novo* (num chip, quase sempre erro).
Ao adicionar um arquivo, o `start.ps1` percebe que ele é mais novo que o banco e reprocessa
(ou rode `py backend\process_genome.py`). Caminhos diferentes: `--pai`, `--mae`, `--filho`.

### Painéis temáticos (`panels/*.yaml`)

As abas Metabolismo, Características e Genes clínicos são geradas a partir de arquivos YAML: criar uma sessão nova é
escrever um arquivo, sem programar. Dois tipos:

- `kind: markers` — SNPs com alelo de efeito (fita + do GRCh37), nível de evidência (`forte`/`moderada`/`fraca`) e um texto
  para 0, 1 e 2 cópias. Ex.: `metabolismo.yaml`, `caracteristicas.yaml`.
- `kind: genes` — genes auditados: sondas do chip, variantes P/LP do ClinVar cobertas e status por pessoa ("a confirmar",
  "portador", "só artefatos", "nada detectado"), com a regra de relato de cada gene (dominante, recessivo, só homozigoto).
  Ex.: `acmg_sf.yaml` (ACMG SF v3.3, 84 genes), `portador.yaml` (doenças recessivas).

```powershell
py backend\panel_defs.py      # valida os YAML e mostra um resumo (erros explicam o que corrigir)
```

O `start.ps1` reprocessa sozinho quando um YAML é mais novo que o banco. SNPs palindrômicos (A/T, C/G) são recusados, a
menos que o marcador declare `palindrome_ok: true`.

### Trilha de aprendizado

A aba **Aprender** e o **modo estudo** transformam o app em material de estudo de bioinformática:

- **Como chegamos aqui**: no detalhe de cada variante (e no APOE), o passo a passo do cálculo, da linha bruta do CSV até a
  dosagem, a herança e o QC, com o código-fonte da função do pipeline que fez cada passo.
- **Glossário**: com o modo estudo ligado, termos sublinhados mostram a definição e um link para a fonte oficial.
- **Console SQL**: consultas somente leitura sobre o `genome.db`, com 16 exercícios corrigidos automaticamente.
- **Notebooks** (`notebooks/`): refazem os painéis com pandas.

```powershell
py -m pip install -r notebooks\requirements.txt
py -m jupyter lab notebooks
```

As saídas dos notebooks mostram os seus genótipos: limpe-as antes de compartilhar
(`py -m jupyter nbconvert --clear-output --inplace notebooks\*.ipynb`).

Desenvolvimento do frontend com hot reload: `cd frontend; npm run dev` → http://127.0.0.1:5173 (proxy `/api` → :8000).

LLM: qualquer modelo do Ollama (`ollama pull llama3.1`). Seleção na barra superior ou por variáveis de ambiente
`LLM_MODEL` / `OLLAMA_URL`. Sem um modelo `llama*` instalado, usa o primeiro disponível.

## Estrutura

```
gen/                      filho.csv + pai.csv e/ou mae.csv (entradas — fora do git)
data/refs/                bases públicas baixadas
data/genome.db            SQLite gerado
backend/
  download_refs.py        download único das referências
  process_genome.py       ETAPA 1: parser, ClinVar, auditoria EOAD, herança, PGx, metabolismo, QC
  panels.py               coordenadas EOAD/APOE
  panel_defs.py           carrega e valida os painéis YAML
  schema.sql              schema do SQLite
  llm.py                  ETAPA 3: wrapper Ollama (streaming, prompts, só loopback)
  server.py               API FastAPI + RAG local + links (ETAPA 2) + serve o frontend
  learn.py, exercises.py  trilha de aprendizado: passo a passo, console SQL, exercícios
panels/                   painéis YAML (metabolismo, características, ACMG SF, portador)
notebooks/                notebooks didáticos (pandas)
frontend/src/
  panels/                 Overview (ideograma), Neuro/EOAD, PGx, Metabolismo, ClinVar, Herança, Chat, Aprender
  components/             Ideogram, VariantTable, VariantDrawer, LlmStream, HowComputed, Term, ui
```

## Banco de dados (`data/genome.db`)

| tabela | conteúdo |
|---|---|
| `samples` | chip, call rate, sexo inferido, estatísticas |
| `genotypes` | todos os genótipos brutos (consulta de qualquer rsID) |
| `variants` | base leve: sondas com anotação ClinVar relevante + genes EOAD, com genótipo/dosagem/QC de cada pessoa (`pai_*`, `mae_*`, `filho_*`; NULL para quem não foi carregado) e origem do alelo no filho |
| `variants_fts` | busca textual (gene, condição, consequência) |
| `pgx` | anotações clínicas PharmGKB nível 1A–3 com o texto do genótipo de cada pessoa |
| `panels`, `panel_markers`, `panel_genes` | painéis YAML: metadados, marcadores por pessoa e auditoria de genes |
| `metabolism` | view do painel de metabolismo (compatibilidade) |
| `reports` | JSON da auditoria EOAD e do QC hereditário (uma dupla por genitor + trio) |
| `genes`, `cytobands` | RefSeq hg19 e bandas para o ideograma |

## Decisões e ressalvas importantes

- **Chips diferentes**: cada membro da família pode ter sido genotipado num chip diferente (Affymetrix/Axiom, com IDs
  `Affx-…`, ou Illumina, com IDs `ilmnseq_rs…`), e só uma parte das posições é comum aos dois. A busca é por rsID
  normalizado (`ilmnseq_rs123` → `rs123`) e, em seguida, por posição.
- **QC por chamada** (`confiável` / `confirmar` / `artefato provável`): microarranjos têm alta taxa de falso-positivo
  para variantes ultrarraras. São marcadas como artefato: homozigotos para variantes P/LP raras, indels raros (a
  codificação `I`/`D` do chip é inconsistente nesses locos), heterozigose em X fora da PAR num indivíduo XY,
  inconsistência mendeliana e alelo fora do REF/ALT. Ficam ocultas por padrão (opção "mostrar artefatos").
- **APOE**: depende de rs429358 e rs7412, que nem todo chip mede. Quando o chip do filho não tem esses SNPs, o APOE
  dele não é determinável, e o app mostra o que dá para concluir a partir dos genitores: os alelos que cada um pode
  ter transmitido e, se os dois tiverem APOE determinável, as combinações possíveis para o filho.
- **Pontos cegos EOAD**: são calculados contra o transcrito canônico (MANE) e contra todas as variantes P/LP do
  ClinVar em PSEN1/APP/PSEN2/APOE. A cobertura de um microarranjo nesses genes é mínima. Para investigar
  Alzheimer familiar precoce, o exame indicado é o sequenciamento clínico desses genes, com aconselhamento genético.
