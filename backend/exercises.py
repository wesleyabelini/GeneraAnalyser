"""
exercises.py — Exercícios de SQL sobre o data/genome.db (trilha de aprendizado).

Cada exercício tem um enunciado, uma dica, a solução e uma explicação. A correção compara o resultado da
consulta do estudante com o da solução (linhas como conjunto, a não ser que "ordered" seja True).
Os enunciados dizem quais colunas retornar, para a correção ser objetiva.

Textos em pt e en via tr() (backend/i18n.py). O campo level ("básico"…) é chave e fica sem tradução aqui.
No inglês, valores em português guardados no banco ('pai', 'caracteristicas'…) aparecem literalmente,
com uma explicação entre parênteses. A solução (SQL) é a mesma nos dois idiomas.
"""
from i18n import tr

EXERCISES = [
    # ------------------------------------------------------------------ básico
    dict(
        id="01_samples", level="básico", topic="SELECT", tables=["samples"],
        title=tr("Conhecendo as amostras", "Getting to know the samples"),
        question=tr("Liste o id, o chip e o call rate de cada amostra. Retorne as colunas id, chip, call_rate.",
                    "List the id, the chip and the call rate of each sample. Return the columns id, chip, call_rate."),
        hint=tr("SELECT coluna1, coluna2 FROM tabela", "SELECT column1, column2 FROM table"),
        solution="SELECT id, chip, call_rate FROM samples",
        explanation=tr("O call rate é a fração de sondas com genótipo determinado. Acima de 98% é considerado bom para "
                       "microarranjos. Repare que pai e filho foram medidos em chips de fabricantes diferentes.",
                       "The call rate is the fraction of probes with a determined genotype. Above 98% is considered good "
                       "for genotyping arrays (microarrays). Notice that father ('pai') and child ('filho') were measured "
                       "on chips from different manufacturers."),
    ),
    dict(
        id="02_mthfr", level="básico", topic="WHERE", tables=["genotypes"],
        title=tr("Buscando um SNP", "Looking up a SNP"),
        question=tr("Qual é o genótipo bruto do pai e do filho no rs1801133 (MTHFR C677T)? Retorne sample, gt.",
                    "What is the raw genotype of each sample at rs1801133 (MTHFR C677T)? Return sample, gt."),
        hint=tr("Filtre a tabela genotypes com WHERE rsid = '...'. Texto em SQL vai entre aspas simples.",
                "Filter the genotypes table with WHERE rsid = '...'. Text in SQL goes between single quotes."),
        solution="SELECT sample, gt FROM genotypes WHERE rsid = 'rs1801133'",
        explanation=tr("A tabela genotypes guarda o genótipo exatamente como veio do arquivo. O rsID é o identificador "
                       "do SNP no dbSNP e é o mesmo em qualquer chip, por isso serve para comparar pessoas.",
                       "The genotypes table stores the genotype exactly as it came in the file. The rsID is the SNP's "
                       "identifier in dbSNP and is the same on any chip, which is why it can be used to compare people."),
    ),
    dict(
        id="03_por_cromossomo", level="básico", topic="GROUP BY", tables=["genotypes"],
        title=tr("Sondas por cromossomo", "Probes per chromosome"),
        question=tr("Quantas sondas cada amostra tem em cada cromossomo? Retorne sample, chrom, n.",
                    "How many probes does each sample have on each chromosome? Return sample, chrom, n."),
        hint=tr("COUNT(*) AS n com GROUP BY sample, chrom.", "COUNT(*) AS n with GROUP BY sample, chrom."),
        solution="SELECT sample, chrom, COUNT(*) AS n FROM genotypes GROUP BY sample, chrom",
        explanation=tr("Cromossomos maiores (1, 2) têm mais sondas. O Y e o MT têm poucas. Compare os dois chips: o "
                       "desenho de cada fabricante privilegia regiões diferentes.",
                       "Larger chromosomes (1, 2) have more probes. Y and MT have few. Compare the chips: each "
                       "manufacturer's design favors different regions."),
    ),
    dict(
        id="04_nocalls", level="básico", topic="WHERE + GROUP BY", tables=["genotypes"],
        title=tr("Sondas sem chamada", "Probes with no call"),
        question=tr("Quantas sondas sem chamada (gt = '--') cada amostra tem? Retorne sample, n.",
                    "How many probes with no call (gt = '--') does each sample have? Return sample, n."),
        hint=tr("Combine WHERE gt = '--' com GROUP BY sample.", "Combine WHERE gt = '--' with GROUP BY sample."),
        solution="SELECT sample, COUNT(*) AS n FROM genotypes WHERE gt = '--' GROUP BY sample",
        explanation=tr("'--' significa que o equipamento não conseguiu decidir o genótipo (sinal fraco ou ambíguo). "
                       "É daqui que sai o call rate: 1 - sem_chamada / total.",
                       "'--' means the instrument could not decide the genotype (weak or ambiguous signal). "
                       "This is where the call rate comes from: 1 - no_calls / total."),
    ),
    # ------------------------------------------------------------ intermediário
    dict(
        id="05_call_rate_chrom", level="intermediário", topic=tr("agregação condicional", "conditional aggregation"),
        tables=["genotypes"],
        title=tr("Call rate por cromossomo", "Call rate per chromosome"),
        question=tr("Calcule o call rate de cada cromossomo para cada amostra (fração de gt diferente de '--'), "
                    "arredondado a 4 casas. Retorne sample, chrom, call_rate.",
                    "Calculate the call rate of each chromosome for each sample (fraction of gt different from '--'), "
                    "rounded to 4 decimal places. Return sample, chrom, call_rate."),
        hint=tr("Em SQLite, uma comparação vale 1 ou 0: SUM(gt <> '--') conta as chamadas. Multiplique por 1.0 para "
                "evitar divisão inteira e use ROUND(x, 4).",
                "In SQLite, a comparison is worth 1 or 0: SUM(gt <> '--') counts the calls. Multiply by 1.0 to "
                "avoid integer division and use ROUND(x, 4)."),
        solution="SELECT sample, chrom, ROUND(1.0 * SUM(gt <> '--') / COUNT(*), 4) AS call_rate "
                 "FROM genotypes GROUP BY sample, chrom",
        explanation=tr("Call rate muito baixo em um cromossomo específico pode indicar problema técnico ou uma "
                       "deleção grande. No Y de uma pessoa XX, o call rate despenca: é assim que se infere o sexo.",
                       "A very low call rate on one specific chromosome may indicate a technical problem or a large "
                       "deletion. On the Y of an XX person, the call rate collapses: that is how sex is inferred."),
    ),
    dict(
        id="06_het_chr21", level="intermediário", topic=tr("funções de texto", "text functions"), tables=["genotypes"],
        title=tr("Heterozigotos no cromossomo 21", "Heterozygotes on chromosome 21"),
        question=tr("Quantos genótipos heterozigotos de SNV (duas letras A/C/G/T diferentes) cada amostra tem no "
                    "cromossomo 21? Retorne sample, n.",
                    "How many heterozygous SNV genotypes (two different A/C/G/T letters) does each sample have on "
                    "chromosome 21? Return sample, n."),
        hint=tr("substr(gt, 1, 1) e substr(gt, 2, 1) pegam cada alelo. Use gt GLOB '[ACGT][ACGT]' para excluir "
                "indels (II, DD, ID) e sem chamada.",
                "substr(gt, 1, 1) and substr(gt, 2, 1) take each allele. Use gt GLOB '[ACGT][ACGT]' to exclude "
                "indels (II, DD, ID) and no-calls."),
        solution="SELECT sample, COUNT(*) AS n FROM genotypes WHERE chrom = '21' AND gt GLOB '[ACGT][ACGT]' "
                 "AND substr(gt, 1, 1) <> substr(gt, 2, 1) GROUP BY sample",
        explanation=tr("A taxa de heterozigose é uma métrica clássica de QC: alta demais sugere contaminação da "
                       "amostra; baixa demais sugere consanguinidade ou perda de heterozigose.",
                       "The heterozygosity rate is a classic QC metric: too high suggests sample contamination; "
                       "too low suggests consanguinity or loss of heterozygosity."),
    ),
    dict(
        id="07_hemizigoto_x", level="intermediário", topic="length()", tables=["genotypes", "samples"],
        title=tr("Chamadas hemizigotas no X", "Hemizygous calls on X"),
        question=tr("Quantas chamadas de uma letra só existem no cromossomo X de cada amostra? Retorne sample, n.",
                    "How many single-letter calls are there on the X chromosome of each sample? Return sample, n."),
        hint="length(gt) = 1.",
        solution="SELECT sample, COUNT(*) AS n FROM genotypes WHERE chrom = 'X' AND length(gt) = 1 GROUP BY sample",
        explanation=tr("Homens (XY) têm uma só cópia do X fora das regiões pseudoautossômicas (PAR), então o chip "
                       "reporta uma letra. É um dos sinais usados para inferir o sexo da amostra.",
                       "Males (XY) have only one copy of X outside the pseudoautosomal regions (PAR), so the chip "
                       "reports a single letter. It is one of the signals used to infer the sample's sex."),
    ),
    dict(
        id="08_posicoes_comuns", level="intermediário", topic="JOIN", tables=["genotypes"],
        title=tr("Posições comuns aos dois chips", "Positions shared by the two chips"),
        question=tr("Quantas linhas resultam ao juntar as sondas do pai com as do filho pela mesma posição "
                    "(chrom e pos)? Retorne uma coluna n.",
                    "How many rows result from joining the father's probes (sample = 'pai') with the child's "
                    "(sample = 'filho') by the same position (chrom and pos)? Return one column n."),
        hint=tr("Junte a tabela com ela mesma usando apelidos: FROM genotypes a JOIN genotypes b ON a.chrom = b.chrom "
                "AND a.pos = b.pos, e filtre a.sample = 'pai' e b.sample = 'filho'.",
                "Join the table with itself using aliases: FROM genotypes a JOIN genotypes b ON a.chrom = b.chrom "
                "AND a.pos = b.pos, and filter a.sample = 'pai' (father) and b.sample = 'filho' (child)."),
        solution="SELECT COUNT(*) AS n FROM genotypes a JOIN genotypes b ON a.chrom = b.chrom AND a.pos = b.pos "
                 "WHERE a.sample = 'pai' AND b.sample = 'filho'",
        explanation=tr("O self-join é a base de toda comparação entre pessoas. Só nas posições comuns aos dois chips "
                       "dá para comparar pai e filho diretamente.",
                       "The self-join is the basis of every comparison between people. Only at the positions shared by "
                       "the two chips can father and child be compared directly."),
    ),
    dict(
        id="09_homozigotos_opostos", level="intermediário", topic=tr("JOIN + filtros", "JOIN + filters"),
        tables=["genotypes"],
        title=tr("Homozigotos opostos (erro mendeliano)", "Opposite homozygotes (Mendelian error)"),
        question=tr("Em autossomos (cromossomos 1 a 22), quantas posições têm o pai homozigoto e o filho homozigoto "
                    "para letras diferentes (ex.: pai AA, filho GG)? Retorne uma coluna n.",
                    "On autosomes (chromosomes 1 to 22), how many positions have the father (sample = 'pai') "
                    "homozygous and the child (sample = 'filho') homozygous for different letters (e.g. father AA, "
                    "child GG)? Return one column n."),
        hint=tr("Os dois genótipos precisam casar com '[ACGT][ACGT]', ter as duas letras iguais e a.gt <> b.gt. "
                "Para excluir X, Y e MT: a.chrom NOT IN ('X', 'Y', 'MT').",
                "Both genotypes must match '[ACGT][ACGT]', have the two letters equal, and a.gt <> b.gt. "
                "To exclude X, Y and MT: a.chrom NOT IN ('X', 'Y', 'MT')."),
        solution="SELECT COUNT(*) AS n FROM genotypes a JOIN genotypes b ON a.chrom = b.chrom AND a.pos = b.pos "
                 "WHERE a.sample = 'pai' AND b.sample = 'filho' AND a.chrom NOT IN ('X', 'Y', 'MT') "
                 "AND a.gt GLOB '[ACGT][ACGT]' AND b.gt GLOB '[ACGT][ACGT]' "
                 "AND substr(a.gt, 1, 1) = substr(a.gt, 2, 1) AND substr(b.gt, 1, 1) = substr(b.gt, 2, 1) "
                 "AND a.gt <> b.gt",
        explanation=tr("Um filho sempre herda um alelo do pai. Se o pai é AA, o filho precisa ter pelo menos um A. "
                       "Homozigotos opostos são impossíveis biologicamente: ou é erro de genotipagem, ou os chips "
                       "leram fitas diferentes (pai AA e filho TT podem ser o mesmo alelo!), ou não há paternidade. "
                       "A taxa baixíssima aqui confirma a relação pai-filho.",
                       "A child always inherits one allele from the father. If the father is AA, the child must have "
                       "at least one A. Opposite homozygotes are biologically impossible: either it is a genotyping "
                       "error, or the chips read different strands (father AA and child TT can be the same allele!), "
                       "or there is no paternity. The very low rate here confirms the father-child relationship."),
    ),
    # --------------------------------------------------------------- avançado
    dict(
        id="10_plp_filho_qc", level="avançado", topic=tr("variantes clínicas", "clinical variants"), tables=["variants"],
        title=tr("Achados patogênicos do filho por QC", "The child's pathogenic findings by QC"),
        question=tr("Quantas variantes patogênicas ou provavelmente patogênicas o filho carrega (filho_dosage > 0), "
                    "agrupadas pela classificação de QC? Retorne filho_qc, n.",
                    "How many pathogenic or likely pathogenic variants does the child carry (filho_dosage > 0), "
                    "grouped by QC classification? Return filho_qc, n. (QC values are stored in Portuguese: "
                    "'confiável' = reliable, 'confirmar' = to confirm, 'artefato provável' = likely artifact.)"),
        hint="sig_class IN ('pathogenic', 'likely_pathogenic').",
        solution="SELECT filho_qc, COUNT(*) AS n FROM variants WHERE sig_class IN ('pathogenic', 'likely_pathogenic') "
                 "AND filho_dosage > 0 GROUP BY filho_qc",
        explanation=tr("A maioria dos 'achados' patogênicos de microarranjo são artefatos. Este é o ponto central de "
                       "Weedon et al. (BMJ 2021): variantes muito raras chamadas por chip têm valor preditivo positivo "
                       "baixo e precisam de confirmação por sequenciamento.",
                       "Most pathogenic 'findings' from a genotyping array are artifacts. This is the central point of "
                       "Weedon et al. (BMJ 2021): very rare variants called by a chip have a low positive predictive "
                       "value and need confirmation by sequencing."),
    ),
    dict(
        id="11_heranca", level="avançado", topic="GROUP BY + ORDER BY", tables=["variants"],
        title=tr("Origem dos alelos no filho", "Origin of the alleles in the child"),
        question=tr("Conte as variantes clínicas por origem do alelo no filho (coluna inheritance), da mais frequente "
                    "para a menos frequente. Retorne inheritance, n.",
                    "Count the clinical variants by origin of the allele in the child (column inheritance), from the "
                    "most frequent to the least frequent. Return inheritance, n. (The values are stored in Portuguese, "
                    "e.g. 'paterna' = paternal, 'materna' = maternal, 'ambígua' = ambiguous.)"),
        hint=tr("ORDER BY n DESC. Aqui a ordem das linhas importa.", "ORDER BY n DESC. Here the order of the rows matters."),
        solution="SELECT inheritance, COUNT(*) AS n FROM variants GROUP BY inheritance ORDER BY n DESC, inheritance",
        ordered=True,
        explanation=tr("'Ambígua' domina porque, sem a mãe genotipada, quando pai e filho são heterozigotos não dá "
                       "para saber de quem veio o alelo. Com um trio completo (pai, mãe e filho) quase tudo seria resolvido.",
                       "'Ambígua' (ambiguous) dominates because, without the mother genotyped, when father and child are "
                       "heterozygous there is no way to know whom the allele came from. With a complete trio (father, "
                       "mother and child) almost everything would be resolved."),
    ),
    dict(
        id="12_estrelas", level="avançado", topic="CASE", tables=["variants"],
        title=tr("Qualidade da evidência no ClinVar", "Quality of the evidence in ClinVar"),
        question=tr("Conte as variantes por número de estrelas de revisão do ClinVar e rotule 0 como 'sem critério', "
                    "1 como 'um submissor', 2 ou mais como 'consenso/painel'. Retorne nivel, n.",
                    "Count the variants by number of ClinVar review stars and label 0 as 'sem critério' (no criteria), "
                    "1 as 'um submissor' (one submitter), 2 or more as 'consenso/painel' (consensus/panel); use these "
                    "Portuguese labels exactly. Return nivel, n."),
        hint="CASE WHEN stars = 0 THEN '...' WHEN stars = 1 THEN '...' ELSE '...' END AS nivel",
        solution="SELECT CASE WHEN stars = 0 THEN 'sem critério' WHEN stars = 1 THEN 'um submissor' "
                 "ELSE 'consenso/painel' END AS nivel, COUNT(*) AS n FROM variants GROUP BY nivel",
        explanation=tr("As estrelas do ClinVar medem a qualidade da revisão, não a gravidade. Uma variante 'patogênica' "
                       "com 0 estrelas vale muito menos que uma com 3 (painel de especialistas).",
                       "ClinVar stars measure the quality of the review, not the severity. A 'pathogenic' variant with "
                       "0 stars is worth much less than one with 3 (expert panel)."),
    ),
    dict(
        id="13_fts_alzheimer", level="avançado", topic=tr("busca textual (FTS5)", "full-text search (FTS5)"),
        tables=["variants", "variants_fts"],
        title=tr("Busca textual por condição", "Full-text search by condition"),
        question=tr("Use a tabela de busca variants_fts para listar as variantes cuja condição menciona 'alzheimer'. "
                    "Retorne rsid, gene, sig_class.",
                    "Use the search table variants_fts to list the variants whose condition mentions 'alzheimer'. "
                    "Return rsid, gene, sig_class."),
        hint="SELECT ... FROM variants WHERE id IN (SELECT rowid FROM variants_fts WHERE variants_fts MATCH "
             "'conditions:alzheimer')",
        solution="SELECT rsid, gene, sig_class FROM variants WHERE id IN "
                 "(SELECT rowid FROM variants_fts WHERE variants_fts MATCH 'conditions:alzheimer')",
        explanation=tr("FTS5 é o índice de texto completo do SQLite: muito mais rápido que LIKE '%...%' e tolerante a "
                       "acentos e maiúsculas. O rowid da tabela FTS aponta para o id da tabela variants.",
                       "FTS5 is SQLite's full-text index: much faster than LIKE '%...%' and tolerant of accents and "
                       "upper/lower case. The rowid of the FTS table points to the id of the variants table."),
    ),
    dict(
        id="14_pgx_1a", level="avançado", topic=tr("farmacogenômica", "pharmacogenomics"), tables=["pgx"],
        title=tr("Anotações farmacogenômicas nível 1A do filho", "The child's level 1A pharmacogenomic annotations"),
        question=tr("Liste gene, rsid e drugs das anotações PharmGKB de nível 1A em que o filho tem texto de "
                    "interpretação (filho_text não nulo). Retorne gene, rsid, drugs.",
                    "List gene, rsid and drugs of the level 1A PharmGKB annotations in which the child has an "
                    "interpretation text (filho_text not null). Return gene, rsid, drugs."),
        hint=tr("level = '1A' AND filho_text IS NOT NULL. Em SQL, compare nulos com IS NULL / IS NOT NULL, nunca com =.",
                "level = '1A' AND filho_text IS NOT NULL. In SQL, compare nulls with IS NULL / IS NOT NULL, never with =."),
        solution="SELECT gene, rsid, drugs FROM pgx WHERE level = '1A' AND filho_text IS NOT NULL",
        explanation=tr("Nível 1A significa que a associação gene-medicamento está em uma diretriz clínica (CPIC, DPWG) "
                       "ou na bula. Ainda assim, o padrão clínico é combinar vários SNPs em um diplótipo (alelos estrela, "
                       "como CYP2C19 *2/*17) e não ler SNPs isolados.",
                       "Level 1A means the gene-drug association is in a clinical guideline (CPIC, DPWG) or on the drug "
                       "label. Even so, the clinical standard is to combine several SNPs into a diplotype (star alleles, "
                       "such as CYP2C19 *2/*17) rather than reading isolated SNPs."),
    ),
    # ------------------------------------------------------------------ painéis (panels/*.yaml)
    dict(
        id="15_caracteristicas", level="básico", topic=tr("WHERE + comparação", "WHERE + comparison"),
        tables=["panel_markers"],
        title=tr("O que mudou de pai para filho?", "What changed from father to child?"),
        question=tr("No painel 'caracteristicas' da tabela panel_markers, liste os marcadores em que pai e filho têm "
                    "genótipos diferentes (os dois genotipados). Retorne name, pai_gt, filho_gt.",
                    "In the 'caracteristicas' (traits) panel of the panel_markers table, list the markers in which "
                    "father and child have different genotypes (both genotyped). Return name, pai_gt, filho_gt."),
        hint=tr("Filtre panel = 'caracteristicas', exija pai_gt IS NOT NULL e filho_gt IS NOT NULL, e compare pai_gt != filho_gt.",
                "Filter panel = 'caracteristicas', require pai_gt IS NOT NULL and filho_gt IS NOT NULL, and compare "
                "pai_gt != filho_gt."),
        solution="SELECT name, pai_gt, filho_gt FROM panel_markers WHERE panel = 'caracteristicas' "
                 "AND pai_gt IS NOT NULL AND filho_gt IS NOT NULL AND pai_gt != filho_gt",
        explanation=tr("Os genótipos já estão normalizados (alelos em ordem alfabética), então comparar texto funciona. "
                       "Cada diferença é um lugar onde o filho recebeu da mãe um alelo que o pai não tem, ou deixou de "
                       "receber um dos alelos do pai. Abra o cartão de cada marcador para ver o que ele influencia.",
                       "The genotypes are already normalized (alleles in alphabetical order), so comparing text works. "
                       "Each difference is a place where the child received from the mother an allele the father does "
                       "not have, or did not receive one of the father's alleles. Open each marker's card to see what "
                       "it influences."),
    ),
    dict(
        id="16_acmg_cegos", level="intermediário", topic=tr("ORDER BY + cobertura", "ORDER BY + coverage"),
        tables=["panel_genes"],
        title=tr("Pontos cegos nos genes acionáveis", "Blind spots in the actionable genes"),
        question=tr("Quais genes do painel 'acmg' (tabela panel_genes) o chip do filho cobre pior? Liste os genes em que "
                    "o chip do filho cobre MENOS de 1% das variantes P/LP conhecidas no ClinVar (filho_plp_covered "
                    "dividido por clinvar_plp). Ignore genes com clinvar_plp = 0. Retorne gene, clinvar_plp, filho_plp_covered.",
                    "Which genes of the 'acmg' panel (table panel_genes) does the child's chip cover worst? List the "
                    "genes in which the child's chip covers LESS than 1% of the P/LP variants known in ClinVar "
                    "(filho_plp_covered divided by clinvar_plp). Ignore genes with clinvar_plp = 0. Return gene, "
                    "clinvar_plp, filho_plp_covered."),
        hint=tr("Multiplique por 1.0 para a divisão não ser inteira: filho_plp_covered * 1.0 / clinvar_plp < 0.01.",
                "Multiply by 1.0 so the division is not an integer division: filho_plp_covered * 1.0 / clinvar_plp < 0.01."),
        solution="SELECT gene, clinvar_plp, filho_plp_covered FROM panel_genes WHERE panel = 'acmg' "
                 "AND clinvar_plp > 0 AND filho_plp_covered * 1.0 / clinvar_plp < 0.01",
        explanation=tr("Em SQLite, inteiro dividido por inteiro dá inteiro (3 / 170 = 0), por isso o * 1.0. O resultado "
                       "mostra por que 'nenhuma variante encontrada' não exclui risco: em muitos genes o chip não mede "
                       "quase nenhuma das variantes patogênicas conhecidas. Por isso estes genes se estudam com sequenciamento.",
                       "In SQLite, integer divided by integer gives an integer (3 / 170 = 0), hence the * 1.0. The result "
                       "shows why 'no variant found' does not rule out risk: in many genes the chip measures almost none "
                       "of the known pathogenic variants. That is why these genes are studied with sequencing."),
    ),
]
