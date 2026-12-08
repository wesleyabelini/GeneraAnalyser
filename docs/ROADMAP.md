# Roadmap: robustez, integridade e utilidade para pesquisa

Este documento avalia o estado atual do GeneraAnalyser e propõe melhorias para preparar a publicação no GitHub, onde
qualquer pessoa poderá analisar os próprios dados (e os da família) localmente. A referência são ferramentas usadas no
mercado de genômica pessoal e em pesquisa.

> Estado avaliado: pipeline `backend/process_genome.py` (~900 linhas), API FastAPI e frontend React, em 2026-11-10.

---

## 1. Diagnóstico

### O que já está bom (e deve ser preservado)

| Ponto forte | Onde |
|---|---|
| Processamento 100% local; o LLM só pode ser acessado por loopback | `backend/llm.py`, `server.py` em 127.0.0.1 |
| QC por chamada contra falsos-positivos de microarranjo (Weedon et al. 2021) | `call_qc` |
| Auditoria de pontos cegos (exons e P/LP do ClinVar não cobertos pelo chip), algo que ferramentas comerciais não mostram | `eoad_audit` |
| QC mendeliano e de concordância do Y entre as duas amostras | `inheritance_qc` |
| Busca por rsID normalizado com fallback por posição, entre chips diferentes | `Sample.lookup` |
| Banco SQLite único e consultável, fácil de inspecionar com SQL | `schema.sql` |

### Lacunas que impedem o uso por outras pessoas

| # | Lacuna | Evidência | Impacto |
|---|---|---|---|
| L1 | Modelo fixo nos papéis pai, mãe e filho (**parcial**: a mãe já é suportada) | `FAMILY = ("pai", "mae", "filho")`; colunas `pai_*`/`mae_*`/`filho_*` no schema; a família presente é lida do banco | Já serve para duo (pai ou mãe + filho) e trio. Ainda não serve para irmãos, casais, avós ou uma pessoa sozinha |
| L2 | Um único formato de entrada (CSV `RSID,CHROMOSOME,POSITION,RESULT`) | `Sample.load` | Não aceita 23andMe, AncestryDNA, MyHeritage, FTDNA, LivingDNA nem VCF |
| L3 | Build de referência assumido como GRCh37 sem verificação | Nenhuma checagem no parser | Um arquivo em GRCh38 seria anotado com posições erradas, sem nenhum aviso |
| L4 | Sem testes automatizados nem CI | — | Regressões silenciosas em lógica clínica |
| L5 | Sem dados de demonstração | Os dados reais ficam em `gen/` | Ninguém consegue experimentar o app sem expor o próprio genoma |
| L6 | Interface e textos só em pt-BR | `panels.py`, prompts e UI | Limita o alcance no GitHub |

### Riscos de integridade científica

| # | Risco | Evidência | Consequência |
|---|---|---|---|
| R1 | **"Raro" depende de AF_EXAC/AF_TGP do VCF do ClinVar** (bases antigas e esparsas). Quando a frequência falta, toda variante P/LP vira "rara" | `process_genome.py:796` | Variantes comuns em populações sub-representadas (incluindo a brasileira) podem ser marcadas como raras, e o contrário também |
| R2 | **SNPs palindrômicos (A/T, C/G) não são tratados**: se o genótipo cabe em {REF, ALT}, ele é usado sem conferir a fita | `dosage()`, `load_pharmgkb` | Se o chip reportar a fita reversa nesses locos, a dosagem sai invertida sem nenhum aviso |
| R3 | Versões das referências não são registradas de forma auditável | Só `clinvar_file_date` | Resultados não reproduzíveis; não dá para dizer "este laudo usou o ClinVar X" |
| R4 | Sexo inferido de forma simples | `stats` | Aneuploidias (XXY, X0) e mosaicismo passam despercebidos e afetam o QC do X |
| R5 | PGx feito SNP a SNP, sem diplótipos estrela | `load_pharmgkb` | O padrão clínico (CPIC) é diplótipo → fenótipo (por exemplo, CYP2C19 \*1/\*17 = metabolizador rápido). O SNP isolado pode enganar |
| R6 | O LLM gera texto sem citações verificáveis | `llm.py` | Alucinações ficam indistinguíveis do conteúdo do banco |

---

## 2. Referências de mercado e pesquisa

| Ferramenta | Tipo | O que vale a pena incorporar | Licença e observações |
|---|---|---|---|
| **Promethease** (SNPedia) | Comercial, relatório de SNPs | Magnitude e "repute" por genótipo; relatório navegável | Dados da SNPedia são CC BY-NC-SA: incompatível com uso comercial e exige atribuição |
| **Genetic Genie / Codegen.eu** | Gratuito, metilação e PGx | Painéis temáticos curtos e explicados | — |
| **Nebula / Sequencing.com / Nucleus** | Comercial | Escores poligênicos por traço, com contexto populacional | Fechados |
| **GEDmatch** | Genealogia | Segmentos IBD por cromossomo, comparação um-a-um | Nuvem; aqui seria a versão local |
| **gene.iobio** | Acadêmico (Utah) | Visualização de cobertura e variantes por gene, triagem em trio | Código aberto |
| **OpenCRAVAT** | Acadêmico, anotação modular | Arquitetura de *annotators* plugáveis que roda offline | MIT; módulos com licenças próprias |
| **Ensembl VEP** (cache offline) | Padrão de pesquisa | Consequência funcional e HGVS consistentes; plugins (AlphaMissense, REVEL, SpliceAI) | Apache 2.0; o cache tem dezenas de GB |
| **bcftools** | Padrão de pesquisa | `+fixref`/`+fill-tags` (fita e palindrômicos), `+liftover`, `+mendelian2`, `roh` | MIT/GPL |
| **PLINK 2** | Padrão de pesquisa | `--check-sex` (F do X), `--make-king` (parentesco), `--homozyg` (ROH), PCA projetada | GPLv3 |
| **PharmCAT** (CPIC/PharmGKB) | Padrão clínico de PGx | Diplótipos estrela → fenótipo → recomendação CPIC, a partir de VCF | MPL 2.0; avisa explicitamente sobre limitações de chip |
| **PGS Catalog + pgsc_calc** | Padrão de pesquisa para PRS | Pesos publicados, harmonização e relatório de cobertura | Pesos com licenças por estudo; chip sem imputação reduz a cobertura |
| **Beagle 5 / Eagle + 1000G** | Imputação e phasing | Aumentar a cobertura do chip; phasing em trio | Local é possível, mas pesado (painel de vários GB) |
| **HaploGrep 3 / yhaplo** | Haplogrupos | Linhagem materna (mtDNA) e paterna (Y) | MIT / licença da 23andMe |
| **ACMG SF v3.x** | Diretriz clínica | Lista de genes acionáveis para achados secundários | Lista pública |
| **gnomAD v4** | Frequência populacional | AF por ancestralidade, incluindo latino-americanos (AMR) | ODbL/CC0; dá para extrair só as posições do chip (alguns MB) |

---

## 3. Melhorias priorizadas

O esforço está indicado como P (dias), M (1–2 semanas) e G (mais de 2 semanas).

### P0 — Pré-requisitos para publicar no GitHub

1. **N amostras + pedigree (L1) — G.** *Passo intermediário feito:* a mãe entra como terceira amostra opcional
   (`gen/mother.csv`), com transmissão por trio (`can_transmit` + `transmission`), QC por dupla e de trio
   (`duo_qc`, `trio_qc`) e a UI lendo a família do banco. O que falta é generalizar além desses três papéis. Trocar `pai`/`filho` por amostras arbitrárias descritas em um arquivo PED/YAML
   (`id`, `pai`, `mãe`, `sexo` opcional). No banco, sair das colunas por pessoa para uma tabela longa
   `variant_calls(variant_id, sample_id, gt, dosage, zyg, qc, note)`. A transmissão passa a ser calculada por trio ou duo
   a partir do pedigree (incluindo trios completos, que resolvem as origens hoje "ambíguas"). No frontend, um seletor
   de amostras no lugar do toggle Pai/Filho/Comparativo. É a mudança mais estrutural, então convém fazê-la antes de qualquer outra.
2. **Parsers de formato (L2) — M.** Detectar o formato pelo cabeçalho: 23andMe, AncestryDNA (alelos em colunas
   separadas), MyHeritage/FTDNA (CSV com aspas), LivingDNA, Genera e VCF. Cada parser converte para um registro
   interno comum, com testes por formato.
3. **Detecção de build (L3) — P.** Comparar as posições de ~50 rsIDs conhecidos com GRCh37 e GRCh38 e recusar ou
   converter (liftover com chain UCSC) quando não for GRCh37.
4. **Dados sintéticos de demo (L5) — P.** Gerar um trio fictício (genótipos sorteados a partir das frequências do 1000G,
   com algumas variantes plantadas: APOE ε4, CYP2C19\*2, um falso-positivo de chip, um erro mendeliano). Isso também serve
   como fixture de teste. `start.ps1 --demo`.
5. **Testes + CI (L4) — M.** Usar `pytest` com testes unitários para `norm_gt`, `dosage` (incluindo palindrômicos),
   `classify`, `transmission`, `apoe_genotype` e `call_qc`. Um teste "golden" roda o pipeline nos dados de demo e compara
   contagens-chave. Adicionar GitHub Actions (Python e `npm run build`) e `ruff` + `tsc --noEmit`.
6. **Proteção contra vazamento — P.** Usar um hook de pre-commit que bloqueie arquivos com cara de genótipo (cabeçalho
   `rsid`, colunas de alelos, `.vcf`, `.db`). O README deve dizer em destaque que dados reais nunca vão para o repositório.
   `SECURITY.md` explica o modelo de ameaça (somente local, sem telemetria).
7. **Licenças e avisos — P.** Escolher a licença do código (MIT ou Apache 2.0). Fazer um `NOTICE` com a licença de cada
   base: ClinVar (domínio público), PharmGKB/ClinPGx (CC BY-SA 4.0), RefSeq/UCSC, e SNPedia/CADD (NC), caso entrem. Incluir
   um aviso médico na UI: "não é diagnóstico; confirme com sequenciamento clínico e aconselhamento genético".

### P1 — Integridade científica

8. **Frequências do gnomAD (R1) — M.** No `download_refs.py`, extrair do gnomAD v4 (exomas e genomas) só as posições dos
   chips suportados, com AF global, AMR, AFR, EUR e NFE. Definir "raro" como AF < 0,1% (P/LP) ou < 1%, conforme o contexto, e
   mostrar a AF por população no drawer. Isso torna o `call_qc` muito mais confiável.
9. **Fita e palindrômicos (R2) — P.** Para A/T e C/G, decidir a fita pela frequência alélica (como faz o `bcftools +fixref`)
   ou marcar "ambíguo de fita" e não reportar dosagem clínica. Registrar a fita adotada na nota da chamada.
10. **Manifesto de reprodutibilidade (R3) — P.** Gravar na tabela `meta` a versão e o sha256 de cada referência, a versão do
    pipeline, o hash das entradas e os parâmetros. Mostrar isso no rodapé da UI e em todo relatório exportado.
11. **QC de amostra no padrão PLINK (R4) — P.** Usar o coeficiente F de heterozigosidade do X, a contagem de chamadas no Y,
    a taxa de heterozigosidade autossômica (que acusa contaminação) e o call rate por cromossomo. Para pares, usar o
    parentesco estimado (KING kinship) e comparar com o pedigree declarado, alertando quando não bater.
12. **Painéis em YAML + ACMG SF — P. *Feito (2026-11-10):*** painéis definidos em `panels/*.yaml`
    (`backend/panel_defs.py` valida), com dois tipos: `markers` (metabolismo, migrado; características) e `genes` (ACMG SF v3.3
    com 84 genes; portador de doenças recessivas com 34 genes). Cada marcador tem nível de evidência (forte/moderada/fraca);
    cada gene tem cobertura do chip, P/LP do ClinVar cobertas, status por pessoa e alerta de risco reprodutivo para o casal.
    Falta migrar o próprio EOAD (exon map, APOE) para o formato `genes`.
13. **Revisão de classificação — P.** Mostrar estrelas de revisão e data da última avaliação. Destacar classificações
    conflitantes e as que mudaram entre versões do ClinVar quando o banco for reprocessado (diff entre execuções).

### P2 — Utilidade para pesquisa

14. **PGx com diplótipos (R5) — M.** Exportar VCF e rodar o **PharmCAT** localmente (Java), ou implementar o caller a partir
    das tabelas de definição de alelos do CPIC para os genes com bom suporte em chip (CYP2C19, CYP2C9, VKORC1, SLCO1B1,
    TPMT, NUDT15, DPYD, CYP3A5). Mostrar diplótipo → fenótipo → recomendação, com a cobertura de cada alelo. CYP2D6 deve
    ficar como "não determinável por chip" (número de cópias e híbridos).
15. **Escores poligênicos — M.** Importar pesos do PGS Catalog (Alzheimer, doença coronariana, diabetes tipo 2, LDL),
    relatar a % de variantes do escore cobertas pelo chip e posicionar o resultado contra a distribuição de referência
    (1000G) **da ancestralidade correspondente**. Escores com cobertura abaixo de ~80% não devem ser exibidos como resultado.
16. **Ancestralidade e haplogrupos — M.** Fazer uma PCA projetada sobre 1000G/HGDP (PLINK 2, com o painel pré-processado),
    estimar ancestralidade continental e determinar haplogrupos de mtDNA (HaploGrep) e do Y. Além de útil, a
    ancestralidade é pré-requisito para interpretar PRS e frequências.
17. **Segmentos IBD/IBS e ROH — M.** Mostrar no ideograma, por cromossomo, os segmentos compartilhados entre cada par
    (IBD0/1/2), como no GEDmatch, e as corridas de homozigose (consanguinidade e UPD). Em trios, fazer o phasing por
    transmissão e mapear os pontos de recombinação.
18. **Exportação e interoperabilidade — P.** Exportar VCF 4.3 normalizado, PLINK (`.pgen`/`.bed`), CSV filtrado e relatório
    em PDF/HTML. Fazer um modo "notebook" com exemplos de SQL e Python sobre o `genome.db` para quem quer pesquisar fora da UI.
19. **Anotação plugável — G.** Reorganizar o pipeline em etapas com interface comum (`Annotator.run(db)`), inspiradas no
    OpenCRAVAT. Assim, colaboradores adicionam AlphaMissense, REVEL, CADD, GWAS Catalog ou SpliceAI sem mexer no núcleo.
    Opcionalmente, ler a saída de um VEP offline, se o usuário tiver o cache.
20. **Imputação opcional — G.** Documentar ou oferecer um script para imputação local com Beagle 5 e o painel 1000G (com aviso
    de tempo e espaço), sinalizando sempre na UI quais genótipos são imputados (com DR2/INFO) e não usando imputados para
    achados clínicos.

### P3 — LLM mais confiável

21. **Respostas com citações (R6) — P.** O contexto do RAG já tem IDs. Exigir no prompt que cada afirmação cite
    `[rsID]`/`[ClinVar:id]` e validar no backend que as citações existem no contexto, destacando na UI as que não foram encontradas.
22. **Guardrails — P.** Usar um prompt de sistema que recuse diagnóstico e dosagem de medicamento e sempre inclua o
    disclaimer. Respostas sobre achados com QC "confirmar" ou "artefato provável" devem dizer isso explicitamente.
23. **Avaliação — M.** Montar um conjunto de ~30 perguntas com respostas esperadas sobre os dados de demo para comparar
    modelos (qwen, gemma, llama, medgemma) em fidelidade aos dados.
24. **Embeddings locais — P.** O `nomic-embed-text` já está instalado. Usá-lo para busca semântica sobre condições, fenótipos
    e anotações PGx, complementando o FTS5.

### P4 — Distribuição

25. **Empacotamento — P.** Criar `pyproject.toml` com um comando `genera` (`genera download`, `genera process --ped family.yaml`,
    `genera serve`) e scripts para Linux/macOS além do `start.ps1`.
26. **Docker Compose — P.** Serviços app + Ollama, com a rede sem saída para a internet (`internal: true`) depois do
    download das referências. Isso dá uma garantia verificável de privacidade.
27. **Internacionalização (L6) — M.** Separar os textos da UI, dos painéis e dos prompts em arquivos de locale (pt-BR e en).

### Trilha de aprendizado (foco em estudo de bioinformática)

O app é usado por quem está aprendendo bioinformática. A ideia é transformar o "relatório" em "laboratório": cada
resultado mostra como foi calculado e pode ser refeito pelo estudante. Como os dados vêm sempre da Genera, esta trilha
tem prioridade sobre os parsers de outros formatos (item 2).

| # | Item | O que ensina | Status |
|---|---|---|---|
| T1 | **"Como chegamos aqui"**: passo a passo de cada cálculo (linha bruta do CSV → normalização → REF/ALT → fita → dosagem → regras de QC; APOE pelos haplótipos), com o código-fonte da função que fez o cálculo | Raciocínio de pipeline | Implementado |
| T2 | **Glossário contextual + modo estudo**: tooltips com definição e link para a fonte oficial (NCBI, Ensembl, ClinVar, PharmGKB) | Vocabulário da área | Implementado |
| T3 | **Console SQL com exercícios**: SQL somente leitura sobre o `genome.db`, navegador de schema, exercícios com correção automática, dica e solução | SQL sobre dados genômicos | Implementado |
| T4 | **Notebooks Jupyter** (`notebooks/`) que refazem os painéis com pandas: CSV bruto, alelos e fita, herança, anotação ClinVar a partir do VCF, falsos-positivos de chip, farmacogenômica | Da interface para o código | Implementado |
| T5 | **Ponte para ferramentas profissionais**: exportar VCF/PLINK e um guia para refazer as análises com `plink --mendel`, `plink --check-sex`, `bcftools stats`, comparando com o app | PLINK, bcftools | Planejado |
| T6 | **Mapeamento com o Rosalind**: REVC (complemento), IPRB/LIA (Mendel), IEV etc., ligados aos pontos do app onde o conceito aparece | Algoritmos básicos | Planejado |
| T7 | **Visualizações didáticas**: quadro de Punnett por variante, métricas de QC explicadas (Ts/Tv, heterozigosidade, call rate por cromossomo), igv.js local | Genética e QC | Planejado |
| T8 | **Modo tutor no chat**: explicações para iniciante, perguntas socráticas e miniexercícios com os próprios dados | Estudo guiado | Planejado |

Cuidado com os notebooks: as saídas das células contêm genótipos reais. Antes de versionar, limpe as saídas
(`jupyter nbconvert --clear-output --inplace notebooks/*.ipynb` ou `nbstripout`).

### Próximos painéis (combinados em 2026-11-10, ainda não feitos)

Ordem combinada, depois dos painéis em YAML, de Características e de Portador/ACMG:

- [ ] **Haplogrupos de mtDNA e do Y** (item 16). Fazer depois que chegar o arquivo da mãe: o mtDNA dela e o do filho devem
      coincidir, e o Y vem do pai. HaploGrep 3 (mtDNA) e yhaplo/ISOGG (Y), rodando localmente.
- [ ] **GWAS Catalog como busca**, não como painel: "o que se sabe sobre este rsID?" no drawer da variante, com tamanho de efeito,
      população do estudo e p-valor. Baixar o catálogo uma vez (`download_refs.py`) e filtrar pelas posições do chip.
- [ ] **Escores poligênicos (PRS)** por último (item 15): exigem ancestralidade, cobertura mínima de ~80% das variantes do escore
      e comunicação cuidadosa (percentil relativo, nunca diagnóstico).
- [ ] Ideias anotadas na discussão: tipagem sanguínea ABO (o alelo O é um indel, codificação I/D pouco confiável no chip);
      SNPedia só como link (licença CC BY-NC-SA, não redistribuir os dados no repositório).

### Pendências para quando chegar o arquivo da mãe (`gen/mother.csv`)

O suporte ao trio está implementado, mas foi testado só com uma mãe sintética. Com o arquivo real:

- [ ] Validar o formato real do CSV (chip Affymetrix ou Illumina, cabeçalho, IDs, sexo inferido, call rate) e conferir o QC
      Mãe→Filho e do trio (erro mendeliano < 1%, X e MT concordantes com a mãe).
- [ ] Exercícios SQL sobre o trio (ex.: "de quem veio cada alelo", erros mendelianos de trio), validados via `/api/learn/check`.
- [ ] Notebook didático de trio (origem dos alelos e fase); os notebooks atuais tratam só pai e filho.
- [ ] Testar a interface interativa: painel de detalhes com 3 colunas, dicas do glossário e o seletor Mãe.

---

## 4. Ordem sugerida

```
Fase 1 (fundação)      4 demo → 5 testes/CI → 1 N amostras + PED → 2 parsers → 3 build
Fase 2 (integridade)   8 gnomAD → 9 palindrômicos → 10 manifesto → 11 QC de amostra → 12 painéis YAML / ACMG SF
Fase 3 (publicação)    6 pre-commit → 7 licenças/avisos → 25 empacotamento → 26 Docker → README em inglês
Fase 4 (pesquisa)      14 PGx diplótipos → 16 ancestralidade → 17 IBD/ROH → 15 PRS → 18 exportação → 21–23 LLM
Fase 5 (ecossistema)   19 anotadores plugáveis → 20 imputação → 27 i18n
```

Os dados de demo e os testes vêm antes da refatoração para N amostras porque ela mexe em praticamente todo o
código; sem um teste golden, não há como garantir que os resultados atuais (QC mendeliano, APOE, auditoria EOAD)
continuem iguais depois dela.
