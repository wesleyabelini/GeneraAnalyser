"""
exercises.py — Exercícios de SQL sobre o data/genome.db (trilha de aprendizado).

Cada exercício tem um enunciado, uma dica, a solução e uma explicação. A correção compara o resultado da
consulta do estudante com o da solução (linhas como conjunto, a não ser que "ordered" seja True).
Os enunciados dizem quais colunas retornar, para a correção ser objetiva.
"""

EXERCISES = [
    # ------------------------------------------------------------------ básico
    dict(
        id="01_samples", level="básico", topic="SELECT", tables=["samples"],
        title="Conhecendo as amostras",
        question="Liste o id, o chip e o call rate de cada amostra. Retorne as colunas id, chip, call_rate.",
        hint="SELECT coluna1, coluna2 FROM tabela",
        solution="SELECT id, chip, call_rate FROM samples",
        explanation="O call rate é a fração de sondas com genótipo determinado. Acima de 98% é considerado bom para "
                    "microarranjos. Repare que pai e filho foram medidos em chips de fabricantes diferentes.",
    ),
    dict(
        id="02_mthfr", level="básico", topic="WHERE", tables=["genotypes"],
        title="Buscando um SNP",
        question="Qual é o genótipo bruto do pai e do filho no rs1801133 (MTHFR C677T)? Retorne sample, gt.",
        hint="Filtre a tabela genotypes com WHERE rsid = '...'. Texto em SQL vai entre aspas simples.",
        solution="SELECT sample, gt FROM genotypes WHERE rsid = 'rs1801133'",
        explanation="A tabela genotypes guarda o genótipo exatamente como veio do arquivo. O rsID é o identificador "
                    "do SNP no dbSNP e é o mesmo em qualquer chip, por isso serve para comparar pessoas.",
    ),
    dict(
        id="03_por_cromossomo", level="básico", topic="GROUP BY", tables=["genotypes"],
        title="Sondas por cromossomo",
        question="Quantas sondas cada amostra tem em cada cromossomo? Retorne sample, chrom, n.",
        hint="COUNT(*) AS n com GROUP BY sample, chrom.",
        solution="SELECT sample, chrom, COUNT(*) AS n FROM genotypes GROUP BY sample, chrom",
        explanation="Cromossomos maiores (1, 2) têm mais sondas. O Y e o MT têm poucas. Compare os dois chips: o "
                    "desenho de cada fabricante privilegia regiões diferentes.",
    ),
    dict(
        id="04_nocalls", level="básico", topic="WHERE + GROUP BY", tables=["genotypes"],
        title="Sondas sem chamada",
        question="Quantas sondas sem chamada (gt = '--') cada amostra tem? Retorne sample, n.",
        hint="Combine WHERE gt = '--' com GROUP BY sample.",
        solution="SELECT sample, COUNT(*) AS n FROM genotypes WHERE gt = '--' GROUP BY sample",
        explanation="'--' significa que o equipamento não conseguiu decidir o genótipo (sinal fraco ou ambíguo). "
                    "É daqui que sai o call rate: 1 - sem_chamada / total.",
    ),
    # ------------------------------------------------------------ intermediário
    dict(
        id="05_call_rate_chrom", level="intermediário", topic="agregação condicional", tables=["genotypes"],
        title="Call rate por cromossomo",
        question="Calcule o call rate de cada cromossomo para cada amostra (fração de gt diferente de '--'), "
                 "arredondado a 4 casas. Retorne sample, chrom, call_rate.",
        hint="Em SQLite, uma comparação vale 1 ou 0: SUM(gt <> '--') conta as chamadas. Multiplique por 1.0 para "
             "evitar divisão inteira e use ROUND(x, 4).",
        solution="SELECT sample, chrom, ROUND(1.0 * SUM(gt <> '--') / COUNT(*), 4) AS call_rate "
                 "FROM genotypes GROUP BY sample, chrom",
        explanation="Call rate muito baixo em um cromossomo específico pode indicar problema técnico ou uma "
                    "deleção grande. No Y de uma pessoa XX, o call rate despenca: é assim que se infere o sexo.",
    ),
    dict(
        id="06_het_chr21", level="intermediário", topic="funções de texto", tables=["genotypes"],
        title="Heterozigotos no cromossomo 21",
        question="Quantos genótipos heterozigotos de SNV (duas letras A/C/G/T diferentes) cada amostra tem no "
                 "cromossomo 21? Retorne sample, n.",
        hint="substr(gt, 1, 1) e substr(gt, 2, 1) pegam cada alelo. Use gt GLOB '[ACGT][ACGT]' para excluir "
             "indels (II, DD, ID) e sem chamada.",
        solution="SELECT sample, COUNT(*) AS n FROM genotypes WHERE chrom = '21' AND gt GLOB '[ACGT][ACGT]' "
                 "AND substr(gt, 1, 1) <> substr(gt, 2, 1) GROUP BY sample",
        explanation="A taxa de heterozigose é uma métrica clássica de QC: alta demais sugere contaminação da "
                    "amostra; baixa demais sugere consanguinidade ou perda de heterozigose.",
    ),
    dict(
        id="07_hemizigoto_x", level="intermediário", topic="length()", tables=["genotypes", "samples"],
        title="Chamadas hemizigotas no X",
        question="Quantas chamadas de uma letra só existem no cromossomo X de cada amostra? Retorne sample, n.",
        hint="length(gt) = 1.",
        solution="SELECT sample, COUNT(*) AS n FROM genotypes WHERE chrom = 'X' AND length(gt) = 1 GROUP BY sample",
        explanation="Homens (XY) têm uma só cópia do X fora das regiões pseudoautossômicas (PAR), então o chip "
                    "reporta uma letra. É um dos sinais usados para inferir o sexo da amostra.",
    ),
    dict(
        id="08_posicoes_comuns", level="intermediário", topic="JOIN", tables=["genotypes"],
        title="Posições comuns aos dois chips",
        question="Quantas linhas resultam ao juntar as sondas do pai com as do filho pela mesma posição "
                 "(chrom e pos)? Retorne uma coluna n.",
        hint="Junte a tabela com ela mesma usando apelidos: FROM genotypes a JOIN genotypes b ON a.chrom = b.chrom "
             "AND a.pos = b.pos, e filtre a.sample = 'pai' e b.sample = 'filho'.",
        solution="SELECT COUNT(*) AS n FROM genotypes a JOIN genotypes b ON a.chrom = b.chrom AND a.pos = b.pos "
                 "WHERE a.sample = 'pai' AND b.sample = 'filho'",
        explanation="O self-join é a base de toda comparação entre pessoas. Só nas posições comuns aos dois chips "
                    "dá para comparar pai e filho diretamente.",
    ),
    dict(
        id="09_homozigotos_opostos", level="intermediário", topic="JOIN + filtros", tables=["genotypes"],
        title="Homozigotos opostos (erro mendeliano)",
        question="Em autossomos (cromossomos 1 a 22), quantas posições têm o pai homozigoto e o filho homozigoto "
                 "para letras diferentes (ex.: pai AA, filho GG)? Retorne uma coluna n.",
        hint="Os dois genótipos precisam casar com '[ACGT][ACGT]', ter as duas letras iguais e a.gt <> b.gt. "
             "Para excluir X, Y e MT: a.chrom NOT IN ('X', 'Y', 'MT').",
        solution="SELECT COUNT(*) AS n FROM genotypes a JOIN genotypes b ON a.chrom = b.chrom AND a.pos = b.pos "
                 "WHERE a.sample = 'pai' AND b.sample = 'filho' AND a.chrom NOT IN ('X', 'Y', 'MT') "
                 "AND a.gt GLOB '[ACGT][ACGT]' AND b.gt GLOB '[ACGT][ACGT]' "
                 "AND substr(a.gt, 1, 1) = substr(a.gt, 2, 1) AND substr(b.gt, 1, 1) = substr(b.gt, 2, 1) "
                 "AND a.gt <> b.gt",
        explanation="Um filho sempre herda um alelo do pai. Se o pai é AA, o filho precisa ter pelo menos um A. "
                    "Homozigotos opostos são impossíveis biologicamente: ou é erro de genotipagem, ou os chips "
                    "leram fitas diferentes (pai AA e filho TT podem ser o mesmo alelo!), ou não há paternidade. "
                    "A taxa baixíssima aqui confirma a relação pai-filho.",
    ),
    # --------------------------------------------------------------- avançado
    dict(
        id="10_plp_filho_qc", level="avançado", topic="variantes clínicas", tables=["variants"],
        title="Achados patogênicos do filho por QC",
        question="Quantas variantes patogênicas ou provavelmente patogênicas o filho carrega (filho_dosage > 0), "
                 "agrupadas pela classificação de QC? Retorne filho_qc, n.",
        hint="sig_class IN ('pathogenic', 'likely_pathogenic').",
        solution="SELECT filho_qc, COUNT(*) AS n FROM variants WHERE sig_class IN ('pathogenic', 'likely_pathogenic') "
                 "AND filho_dosage > 0 GROUP BY filho_qc",
        explanation="A maioria dos 'achados' patogênicos de microarranjo são artefatos. Este é o ponto central de "
                    "Weedon et al. (BMJ 2021): variantes muito raras chamadas por chip têm valor preditivo positivo "
                    "baixo e precisam de confirmação por sequenciamento.",
    ),
    dict(
        id="11_heranca", level="avançado", topic="GROUP BY + ORDER BY", tables=["variants"],
        title="Origem dos alelos no filho",
        question="Conte as variantes clínicas por origem do alelo no filho (coluna inheritance), da mais frequente "
                 "para a menos frequente. Retorne inheritance, n.",
        hint="ORDER BY n DESC. Aqui a ordem das linhas importa.",
        solution="SELECT inheritance, COUNT(*) AS n FROM variants GROUP BY inheritance ORDER BY n DESC, inheritance",
        ordered=True,
        explanation="'Ambígua' domina porque, sem a mãe genotipada, quando pai e filho são heterozigotos não dá "
                    "para saber de quem veio o alelo. Com um trio completo (pai, mãe e filho) quase tudo seria resolvido.",
    ),
    dict(
        id="12_estrelas", level="avançado", topic="CASE", tables=["variants"],
        title="Qualidade da evidência no ClinVar",
        question="Conte as variantes por número de estrelas de revisão do ClinVar e rotule 0 como 'sem critério', "
                 "1 como 'um submissor', 2 ou mais como 'consenso/painel'. Retorne nivel, n.",
        hint="CASE WHEN stars = 0 THEN '...' WHEN stars = 1 THEN '...' ELSE '...' END AS nivel",
        solution="SELECT CASE WHEN stars = 0 THEN 'sem critério' WHEN stars = 1 THEN 'um submissor' "
                 "ELSE 'consenso/painel' END AS nivel, COUNT(*) AS n FROM variants GROUP BY nivel",
        explanation="As estrelas do ClinVar medem a qualidade da revisão, não a gravidade. Uma variante 'patogênica' "
                    "com 0 estrelas vale muito menos que uma com 3 (painel de especialistas).",
    ),
    dict(
        id="13_fts_alzheimer", level="avançado", topic="busca textual (FTS5)", tables=["variants", "variants_fts"],
        title="Busca textual por condição",
        question="Use a tabela de busca variants_fts para listar as variantes cuja condição menciona 'alzheimer'. "
                 "Retorne rsid, gene, sig_class.",
        hint="SELECT ... FROM variants WHERE id IN (SELECT rowid FROM variants_fts WHERE variants_fts MATCH "
             "'conditions:alzheimer')",
        solution="SELECT rsid, gene, sig_class FROM variants WHERE id IN "
                 "(SELECT rowid FROM variants_fts WHERE variants_fts MATCH 'conditions:alzheimer')",
        explanation="FTS5 é o índice de texto completo do SQLite: muito mais rápido que LIKE '%...%' e tolerante a "
                    "acentos e maiúsculas. O rowid da tabela FTS aponta para o id da tabela variants.",
    ),
    dict(
        id="14_pgx_1a", level="avançado", topic="farmacogenômica", tables=["pgx"],
        title="Anotações farmacogenômicas nível 1A do filho",
        question="Liste gene, rsid e drugs das anotações PharmGKB de nível 1A em que o filho tem texto de "
                 "interpretação (filho_text não nulo). Retorne gene, rsid, drugs.",
        hint="level = '1A' AND filho_text IS NOT NULL. Em SQL, compare nulos com IS NULL / IS NOT NULL, nunca com =.",
        solution="SELECT gene, rsid, drugs FROM pgx WHERE level = '1A' AND filho_text IS NOT NULL",
        explanation="Nível 1A significa que a associação gene-medicamento está em uma diretriz clínica (CPIC, DPWG) "
                    "ou na bula. Ainda assim, o padrão clínico é combinar vários SNPs em um diplótipo (alelos estrela, "
                    "como CYP2C19 *2/*17) e não ler SNPs isolados.",
    ),
    # ------------------------------------------------------------------ painéis (panels/*.yaml)
    dict(
        id="15_caracteristicas", level="básico", topic="WHERE + comparação", tables=["panel_markers"],
        title="O que mudou de pai para filho?",
        question="No painel 'caracteristicas' da tabela panel_markers, liste os marcadores em que pai e filho têm "
                 "genótipos diferentes (os dois genotipados). Retorne name, pai_gt, filho_gt.",
        hint="Filtre panel = 'caracteristicas', exija pai_gt IS NOT NULL e filho_gt IS NOT NULL, e compare pai_gt != filho_gt.",
        solution="SELECT name, pai_gt, filho_gt FROM panel_markers WHERE panel = 'caracteristicas' "
                 "AND pai_gt IS NOT NULL AND filho_gt IS NOT NULL AND pai_gt != filho_gt",
        explanation="Os genótipos já estão normalizados (alelos em ordem alfabética), então comparar texto funciona. "
                    "Cada diferença é um lugar onde o filho recebeu da mãe um alelo que o pai não tem, ou deixou de "
                    "receber um dos alelos do pai. Abra o cartão de cada marcador para ver o que ele influencia.",
    ),
    dict(
        id="16_acmg_cegos", level="intermediário", topic="ORDER BY + cobertura", tables=["panel_genes"],
        title="Pontos cegos nos genes acionáveis",
        question="Quais genes do painel 'acmg' (tabela panel_genes) o chip do filho cobre pior? Liste os genes em que "
                 "o chip do filho cobre MENOS de 1% das variantes P/LP conhecidas no ClinVar (filho_plp_covered "
                 "dividido por clinvar_plp). Ignore genes com clinvar_plp = 0. Retorne gene, clinvar_plp, filho_plp_covered.",
        hint="Multiplique por 1.0 para a divisão não ser inteira: filho_plp_covered * 1.0 / clinvar_plp < 0.01.",
        solution="SELECT gene, clinvar_plp, filho_plp_covered FROM panel_genes WHERE panel = 'acmg' "
                 "AND clinvar_plp > 0 AND filho_plp_covered * 1.0 / clinvar_plp < 0.01",
        explanation="Em SQLite, inteiro dividido por inteiro dá inteiro (3 / 170 = 0), por isso o * 1.0. O resultado "
                    "mostra por que 'nenhuma variante encontrada' não exclui risco: em muitos genes o chip não mede "
                    "quase nenhuma das variantes patogênicas conhecidas. Por isso estes genes se estudam com sequenciamento.",
    ),
]
