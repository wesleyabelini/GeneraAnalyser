// Glossário da trilha de aprendizado: definições curtas em linguagem de iniciante + fonte oficial.
// Bilíngue: cada texto é um par [pt, en]; os campos exibidos são getters que usam t(), então os consumidores
// (Term, LearnPanel) continuam lendo GLOSSARY[k].term / .short / .more / .group / .source.label.
import { t } from "./i18n";

export interface GlossaryTerm {
  term: string;
  short: string;
  more?: string;
  source: { label: string; url: string };
  /** Rótulo do grupo no idioma atual (igual a um item de GLOSSARY_GROUPS). */
  group: string;
}

type Pair = readonly [pt: string, en: string];
type GroupKey = "Genética básica" | "Dados de chip" | "Anotação clínica" | "Herança" | "Farmacogenômica";

const GROUP_EN: Record<GroupKey, string> = {
  "Genética básica": "Basic genetics",
  "Dados de chip": "Chip data",
  "Anotação clínica": "Clinical annotation",
  "Herança": "Inheritance",
  "Farmacogenômica": "Pharmacogenomics",
};
const GROUP_KEYS = Object.keys(GROUP_EN) as GroupKey[];

/** Rótulo de um grupo no idioma atual. */
export const groupLabel = (g: GroupKey): string => t(g, GROUP_EN[g]);

interface Raw {
  term: Pair | string;
  group: GroupKey;
  short: Pair;
  more?: Pair;
  source: { label: Pair | string; url: string };
}

const pick = (p: Pair | string) => (typeof p === "string" ? p : t(p[0], p[1]));

function mk(r: Raw): GlossaryTerm {
  const o = {
    get term() { return pick(r.term); },
    get short() { return pick(r.short); },
    get group() { return groupLabel(r.group); },
    source: { get label() { return pick(r.source.label); }, url: r.source.url },
  } as GlossaryTerm;
  if (r.more) {
    const more = r.more;
    Object.defineProperty(o, "more", { get: () => pick(more), enumerable: true });
  }
  return o;
}

const NHGRI = (slug: string) => `https://www.genome.gov/genetics-glossary/${slug}`;

const RAW: Record<string, Raw> = {
  snp: {
    term: "SNP", group: "Genética básica",
    short: [
      "Polimorfismo de nucleotídeo único: uma posição do genoma onde pessoas diferentes podem ter letras (bases) diferentes.",
      "Single-nucleotide polymorphism: a position in the genome where different people can have different letters (bases).",
    ],
    more: [
      "É o tipo mais comum de variação genética. Um microarranjo mede centenas de milhares de SNPs escolhidos previamente.",
      "It is the most common type of genetic variation. A genotyping array measures hundreds of thousands of pre-selected SNPs.",
    ],
    source: { label: "NHGRI", url: NHGRI("Single-Nucleotide-Polymorphisms") },
  },
  rsid: {
    term: "rsID", group: "Genética básica",
    short: [
      "Identificador de um SNP no dbSNP (ex.: rs1801133). É o mesmo em qualquer laboratório ou chip.",
      "Identifier of a SNP in dbSNP (e.g. rs1801133). It is the same in any lab or chip.",
    ],
    more: [
      "Por isso é a chave usada para comparar pessoas e consultar bases como ClinVar, SNPedia e PharmGKB.",
      "That is why it is the key used to compare people and to look up databases such as ClinVar, SNPedia and PharmGKB.",
    ],
    source: { label: "dbSNP (NCBI)", url: "https://www.ncbi.nlm.nih.gov/snp/docs/RefSNP_about/" },
  },
  alelo: {
    term: ["Alelo", "Allele"], group: "Genética básica",
    short: [
      "Cada versão possível de uma posição ou gene. Num SNP, cada letra possível (ex.: C ou T) é um alelo.",
      "Each possible version of a position or gene. In a SNP, each possible letter (e.g. C or T) is an allele.",
    ],
    source: { label: "NHGRI", url: NHGRI("Allele") },
  },
  genotipo: {
    term: ["Genótipo", "Genotype"], group: "Genética básica",
    short: [
      "O par de alelos que uma pessoa tem numa posição: um herdado do pai e outro da mãe (ex.: AG).",
      "The pair of alleles a person has at a position: one inherited from the father and one from the mother (e.g. AG).",
    ],
    more: [
      "O genótipo não tem ordem: AG e GA são a mesma coisa. Por isso o pipeline ordena as letras (normalização).",
      "A genotype has no order: AG and GA are the same thing. That is why the pipeline sorts the letters (normalization).",
    ],
    source: { label: "NHGRI", url: NHGRI("genotype") },
  },
  heterozigoto: {
    term: ["Heterozigoto", "Heterozygous"], group: "Genética básica",
    short: [
      "Os dois alelos são diferentes (ex.: AG). Dosagem 1 do alelo variante.",
      "The two alleles are different (e.g. AG). Dosage 1 of the variant allele.",
    ],
    source: { label: "NHGRI", url: NHGRI("heterozygous") },
  },
  homozigoto: {
    term: ["Homozigoto", "Homozygous"], group: "Genética básica",
    short: [
      "Os dois alelos são iguais (ex.: AA ou GG). Dosagem 0 ou 2 do alelo variante.",
      "The two alleles are the same (e.g. AA or GG). Dosage 0 or 2 of the variant allele.",
    ],
    source: { label: "NHGRI", url: NHGRI("homozygous") },
  },
  hemizigoto: {
    term: ["Hemizigoto", "Hemizygous"], group: "Genética básica",
    short: [
      "Só existe uma cópia daquele cromossomo: X e Y em homens (XY) e o DNA mitocondrial.",
      "There is only one copy of that chromosome: X and Y in males (XY), and mitochondrial DNA.",
    ],
    more: [
      "O chip reporta uma letra só (ex.: 'C'). Um heterozigoto no X de um homem, fora da PAR, é biologicamente impossível.",
      "The chip reports a single letter (e.g. 'C'). A heterozygous call on a male's X, outside the PAR, is biologically impossible.",
    ],
    source: { label: "NHGRI", url: NHGRI("Hemizygous") },
  },
  autossomo: {
    term: ["Autossomo", "Autosome"], group: "Genética básica",
    short: [
      "Os cromossomos 1 a 22, que existem em duas cópias em todas as pessoas, independentemente do sexo.",
      "Chromosomes 1 to 22, which everyone has in two copies, regardless of sex.",
    ],
    source: { label: "NHGRI", url: NHGRI("Autosome") },
  },
  mt: {
    term: ["DNA mitocondrial (MT)", "Mitochondrial DNA (MT)"], group: "Genética básica",
    short: [
      "Pequeno genoma circular das mitocôndrias. É herdado só da mãe.",
      "The small circular genome of the mitochondria. It is inherited only from the mother.",
    ],
    source: { label: "NHGRI", url: NHGRI("Mitochondrial-DNA") },
  },
  par: {
    term: ["PAR (região pseudoautossômica)", "PAR (pseudoautosomal region)"], group: "Genética básica",
    short: [
      "Pontas do X e do Y que são iguais entre si. Ali, homens têm duas cópias e podem ser heterozigotos.",
      "The tips of X and Y that match each other. There, males have two copies and can be heterozygous.",
    ],
    source: { label: "GRC (NCBI)", url: "https://www.ncbi.nlm.nih.gov/grc/human" },
  },
  indel: {
    term: "Indel", group: "Genética básica",
    short: [
      "Inserção ou deleção de uma ou mais bases. No chip aparece como I (inserção) e D (deleção).",
      "Insertion or deletion of one or more bases. On the chip it shows up as I (insertion) and D (deletion).",
    ],
    more: [
      "A codificação I/D dos chips é pouco confiável para indels raros: por isso o QC marca muitos como artefato.",
      "The chips' I/D coding is unreliable for rare indels: that is why QC flags many of them as artifacts.",
    ],
    source: { label: "NHGRI", url: NHGRI("Indel") },
  },
  exon: {
    term: ["Éxon", "Exon"], group: "Genética básica",
    short: [
      "Trecho do gene que fica no RNA maduro. Os éxons codificantes viram a proteína.",
      "A stretch of the gene that remains in the mature RNA. Coding exons are translated into the protein.",
    ],
    source: { label: "NHGRI", url: NHGRI("Exon") },
  },
  haplotipo: {
    term: ["Haplótipo", "Haplotype"], group: "Herança",
    short: [
      "Combinação de alelos de várias posições que estão no mesmo cromossomo e costumam ser herdadas juntas.",
      "A combination of alleles at several positions on the same chromosome that tend to be inherited together.",
    ],
    more: [
      "Ex.: os alelos ε2/ε3/ε4 do APOE são haplótipos de dois SNPs (rs429358 e rs7412).",
      "E.g. the APOE ε2/ε3/ε4 alleles are haplotypes of two SNPs (rs429358 and rs7412).",
    ],
    source: { label: "NHGRI", url: NHGRI("haplotype") },
  },
  // ---------------------------------------------------------------- dados de chip
  microarranjo: {
    term: ["Microarranjo (chip de SNP)", "Genotyping array (SNP chip)"], group: "Dados de chip",
    short: [
      "Lâmina com sondas que medem posições pré-definidas do genoma (~600 mil). Não lê o genoma inteiro.",
      "A slide with probes that measure pre-defined positions of the genome (~600 thousand). It does not read the whole genome.",
    ],
    more: [
      "É barato e muito bom para SNPs comuns, mas erra bastante em variantes raras e não vê o que não foi desenhado no chip.",
      "It is cheap and very good for common SNPs, but it makes many errors on rare variants and cannot see anything the chip was not designed for.",
    ],
    source: { label: "NHGRI", url: NHGRI("Microarray-Technology") },
  },
  sonda: {
    term: ["Sonda", "Probe"], group: "Dados de chip",
    short: [
      "Cada ponto do chip que mede uma posição. Tem um ID do fabricante (Affx-…, ilmnseq_rs…) além do rsID.",
      "Each spot on the chip that measures one position. It has a manufacturer ID (Affx-…, ilmnseq_rs…) besides the rsID.",
    ],
    source: { label: "NHGRI", url: NHGRI("Microarray-Technology") },
  },
  callrate: {
    term: "Call rate", group: "Dados de chip",
    short: [
      "Fração das sondas em que o equipamento conseguiu decidir o genótipo. '--' é uma sonda sem chamada.",
      "The fraction of probes for which the instrument could decide the genotype. '--' is a probe with no call.",
    ],
    more: [
      "Acima de ~98% é bom. Em pesquisa, amostras com call rate baixo são descartadas (PLINK --mind).",
      "Above ~98% is good. In research, samples with a low call rate are discarded (PLINK --mind).",
    ],
    source: { label: "PLINK", url: "https://www.cog-genomics.org/plink/1.9/filter" },
  },
  grch37: {
    term: "GRCh37 / hg19", group: "Dados de chip",
    short: [
      "Versão do genoma humano de referência usada para dar as coordenadas (cromossomo:posição).",
      "The version of the human reference genome used for the coordinates (chromosome:position).",
    ],
    more: [
      "A versão mais nova é a GRCh38. As posições mudam entre versões, então nunca misture as duas sem conversão (liftover).",
      "The newer version is GRCh38. Positions change between versions, so never mix the two without conversion (liftover).",
    ],
    source: { label: "GRC (NCBI)", url: "https://www.ncbi.nlm.nih.gov/grc/human" },
  },
  refalt: {
    term: "REF / ALT", group: "Dados de chip",
    short: [
      "REF é a base do genoma de referência; ALT é a base alterada (a variante). Sempre na fita + do genoma.",
      "REF is the base in the reference genome; ALT is the altered base (the variant). Always on the genome's + strand.",
    ],
    source: { label: ["Especificação VCF", "VCF specification"], url: "https://samtools.github.io/hts-specs/VCFv4.3.pdf" },
  },
  dosagem: {
    term: ["Dosagem", "Dosage"], group: "Dados de chip",
    short: [
      "Número de cópias do alelo ALT no genótipo: 0, 1 ou 2. É o número que entra nas análises.",
      "The number of copies of the ALT allele in the genotype: 0, 1 or 2. It is the number used in the analyses.",
    ],
    source: { label: ["PLINK (formatos)", "PLINK (formats)"], url: "https://www.cog-genomics.org/plink/2.0/formats" },
  },
  fita: {
    term: ["Fita e complemento", "Strand and complement"], group: "Dados de chip",
    short: [
      "O DNA tem duas fitas. A pareia com T e C com G. Um chip pode reportar a fita oposta à da referência.",
      "DNA has two strands. A pairs with T and C with G. A chip may report the strand opposite to the reference.",
    ],
    more: [
      "Nesse caso o genótipo é complementado (A↔T, C↔G) antes de comparar com REF/ALT. É o problema REVC do Rosalind.",
      "In that case the genotype is complemented (A↔T, C↔G) before comparing with REF/ALT. It is Rosalind's REVC problem.",
    ],
    source: { label: "Rosalind REVC", url: "https://rosalind.info/problems/revc/" },
  },
  palindromico: {
    term: ["SNP palindrômico", "Palindromic SNP"], group: "Dados de chip",
    short: [
      "SNP A/T ou C/G: o complemento tem as mesmas letras, então não dá para saber pela letra qual fita foi lida.",
      "An A/T or C/G SNP: the complement has the same letters, so the letter alone cannot tell which strand was read.",
    ],
    source: { label: "Illumina TOP/BOT", url: "https://www.illumina.com/documents/products/technotes/technote_topbot.pdf" },
  },
  falsopositivo: {
    term: ["Falso-positivo de chip", "Chip false positive"], group: "Dados de chip",
    short: [
      "Variantes muito raras chamadas por microarranjo são frequentemente erros. Precisam de confirmação por sequenciamento.",
      "Very rare variants called by a genotyping array are often errors. They need confirmation by sequencing.",
    ],
    source: { label: "Weedon et al., BMJ 2021", url: "https://www.bmj.com/content/372/n214" },
  },
  qc: {
    term: ["QC da chamada", "Call QC"], group: "Dados de chip",
    short: [
      "Classificação deste app: confiável, confirmar (rara, precisa de sequenciamento) ou artefato provável.",
      "This app's classification: reliable, confirm (rare, needs sequencing) or likely artifact.",
    ],
    more: [
      "Veja o passo a passo de cada variante: ele mostra cada regra testada e qual disparou.",
      "See each variant's step-by-step: it shows every rule tested and which one fired.",
    ],
    source: { label: "Weedon et al., BMJ 2021", url: "https://www.bmj.com/content/372/n214" },
  },
  // ---------------------------------------------------------------- anotação clínica
  clinvar: {
    term: "ClinVar", group: "Anotação clínica",
    short: [
      "Base pública do NCBI que reúne interpretações clínicas de variantes enviadas por laboratórios.",
      "A public NCBI database that gathers clinical interpretations of variants submitted by laboratories.",
    ],
    source: { label: "ClinVar", url: "https://www.ncbi.nlm.nih.gov/clinvar/intro/" },
  },
  clnsig: {
    term: ["Classificação (P / LP / VUS / B)", "Classification (P / LP / VUS / B)"], group: "Anotação clínica",
    short: [
      "Patogênica, provavelmente patogênica, significado incerto (VUS), provavelmente benigna ou benigna.",
      "Pathogenic, likely pathogenic, uncertain significance (VUS), likely benign or benign.",
    ],
    more: [
      "Segue os critérios ACMG/AMP (Richards et al., 2015). VUS não deve ser usada para decisão clínica.",
      "It follows the ACMG/AMP criteria (Richards et al., 2015). A VUS must not be used for clinical decisions.",
    ],
    source: { label: "ACMG/AMP 2015", url: "https://pubmed.ncbi.nlm.nih.gov/25741868/" },
  },
  estrelas: {
    term: ["Estrelas de revisão", "Review stars"], group: "Anotação clínica",
    short: [
      "Medem a qualidade da evidência no ClinVar (0 a 4), não a gravidade. 0 = sem critério; 4 = diretriz prática.",
      "They measure the quality of the evidence in ClinVar (0 to 4), not severity. 0 = no assertion criteria; 4 = practice guideline.",
    ],
    source: { label: "ClinVar", url: "https://www.ncbi.nlm.nih.gov/clinvar/docs/review_status/" },
  },
  af: {
    term: ["Frequência alélica (AF)", "Allele frequency (AF)"], group: "Anotação clínica",
    short: [
      "Proporção de cromossomos na população que carregam o alelo. Rara = abaixo de 1%.",
      "The proportion of chromosomes in the population that carry the allele. Rare = below 1%.",
    ],
    more: [
      "Este app usa ExAC e 1000 Genomes (vindos do ClinVar). A referência atual é o gnomAD, que tem frequências por população.",
      "This app uses ExAC and 1000 Genomes (from ClinVar). The current reference is gnomAD, which has per-population frequencies.",
    ],
    source: { label: "gnomAD", url: "https://gnomad.broadinstitute.org/help" },
  },
  consequencia: {
    term: ["Consequência", "Consequence"], group: "Anotação clínica",
    short: [
      "Efeito previsto da variante no gene: missense (troca um aminoácido), nonsense (para a proteína), frameshift, splice…",
      "The predicted effect of the variant on the gene: missense (changes one amino acid), nonsense (stops the protein), frameshift, splice…",
    ],
    source: { label: "Ensembl", url: "https://www.ensembl.org/info/genome/variation/prediction/predicted_data.html" },
  },
  hgvs: {
    term: "HGVS", group: "Anotação clínica",
    short: [
      "Nomenclatura padrão de variantes. Ex.: NM_005957.5:c.665C>T descreve a troca no transcrito do MTHFR.",
      "The standard variant nomenclature. E.g. NM_005957.5:c.665C>T describes the change in the MTHFR transcript.",
    ],
    source: { label: "HGVS", url: "https://hgvs-nomenclature.org/" },
  },
  mane: {
    term: ["Transcrito canônico (MANE)", "Canonical transcript (MANE)"], group: "Anotação clínica",
    short: [
      "Um gene tem vários transcritos. O MANE Select é o transcrito de referência acordado entre NCBI e Ensembl.",
      "A gene has several transcripts. MANE Select is the reference transcript agreed on by NCBI and Ensembl.",
    ],
    source: { label: "MANE (NCBI)", url: "https://www.ncbi.nlm.nih.gov/refseq/MANE/" },
  },
  penetrancia: {
    term: ["Penetrância", "Penetrance"], group: "Anotação clínica",
    short: [
      "Probabilidade de quem tem a variante desenvolver a doença. Variantes de risco (como APOE ε4) têm penetrância incompleta.",
      "The probability that someone with the variant develops the disease. Risk variants (such as APOE ε4) have incomplete penetrance.",
    ],
    source: { label: "MedlinePlus", url: "https://medlineplus.gov/genetics/understanding/inheritance/penetranceexpressivity/" },
  },
  apoe: {
    term: "APOE", group: "Anotação clínica",
    short: [
      "Gene da apolipoproteína E. O alelo ε4 aumenta o risco de Alzheimer tardio; ε2 está associado a risco menor.",
      "The apolipoprotein E gene. The ε4 allele increases the risk of late-onset Alzheimer's; ε2 is associated with lower risk.",
    ],
    source: { label: "MedlinePlus", url: "https://medlineplus.gov/genetics/gene/apoe/" },
  },
  eoad: {
    term: "EOAD", group: "Anotação clínica",
    short: [
      "Alzheimer de início precoce (antes dos 65). As formas familiares são causadas por variantes em PSEN1, PSEN2 e APP.",
      "Early-onset Alzheimer's disease (before 65). The familial forms are caused by variants in PSEN1, PSEN2 and APP.",
    ],
    source: { label: "MedlinePlus", url: "https://medlineplus.gov/genetics/condition/alzheimer-disease/" },
  },
  acmg: {
    term: ["ACMG SF (achados secundários)", "ACMG SF (secondary findings)"], group: "Anotação clínica",
    short: [
      "Lista de genes em que a ACMG recomenda relatar variantes patogênicas achadas por acaso, porque há prevenção ou tratamento.",
      "A list of genes in which the ACMG recommends reporting pathogenic variants found incidentally, because prevention or treatment exists.",
    ],
    more: [
      "A versão 3.3 (2025) tem 84 genes: câncer hereditário, cardiopatias, alguns erros inatos do metabolismo e outros.",
      "Version 3.3 (2025) has 84 genes: hereditary cancer, heart conditions, some inborn errors of metabolism and others.",
    ],
    source: { label: "Miller et al., Genet Med 2023", url: "https://pmc.ncbi.nlm.nih.gov/articles/PMC10524344/" },
  },
  evidencia: {
    term: ["Nível de evidência", "Evidence level"], group: "Anotação clínica",
    short: [
      "Quão sólida é a associação de um marcador: forte (replicada, efeito claro), moderada (efeito pequeno) ou fraca (pouca ou conflitante).",
      "How solid a marker's association is: strong (replicated, clear effect), moderate (small effect) or weak (scarce or conflicting).",
    ],
    more: [
      "Definido para cada marcador em panels/*.yaml. É uma curadoria do projeto, inspirada nos níveis do PharmGKB e nas estrelas do ClinVar.",
      "Set for each marker in panels/*.yaml. It is this project's own curation, inspired by PharmGKB levels and ClinVar stars.",
    ],
    source: { label: ["PharmGKB — níveis", "PharmGKB — levels"], url: "https://www.pharmgkb.org/page/clinAnnLevels" },
  },
  // ---------------------------------------------------------------- herança
  mendel: {
    term: ["Herança mendeliana", "Mendelian inheritance"], group: "Herança",
    short: [
      "Cada pessoa recebe um alelo de cada genitor em cada autossomo.",
      "Each person receives one allele from each parent on every autosome.",
    ],
    more: [
      "Se o pai é AA, o filho tem obrigatoriamente pelo menos um A. É o problema IPRB do Rosalind.",
      "If the father is AA, the child must have at least one A. It is Rosalind's IPRB problem.",
    ],
    source: { label: "NHGRI", url: NHGRI("Mendelian-Inheritance") },
  },
  erromendeliano: {
    term: ["Erro mendeliano", "Mendelian error"], group: "Herança",
    short: [
      "Genótipos de genitor e filho impossíveis pela herança (ex.: pai AA, filho GG). Indica erro de chip ou de fita.",
      "Parent and child genotypes that inheritance cannot explain (e.g. father AA, child GG). It points to a chip or strand error.",
    ],
    more: [
      "No trio, também conta quando nenhuma combinação de um alelo do pai com um da mãe forma o genótipo do filho.",
      "In a trio, it also counts when no combination of one allele from the father and one from the mother forms the child's genotype.",
    ],
    source: { label: "PLINK --mendel", url: "https://www.cog-genomics.org/plink/1.9/basic_stats#mendel" },
  },
  ibs: {
    term: ["IBS (identidade por estado)", "IBS (identity by state)"], group: "Herança",
    short: [
      "Quantos alelos duas pessoas compartilham numa posição: IBS0, IBS1 ou IBS2. Genitor e filho nunca têm IBS0.",
      "How many alleles two people share at a position: IBS0, IBS1 or IBS2. A parent and child never have IBS0.",
    ],
    source: { label: "PLINK", url: "https://www.cog-genomics.org/plink/1.9/distance" },
  },
  recessivo: {
    term: ["Herança recessiva", "Recessive inheritance"], group: "Herança",
    short: [
      "A doença só aparece com duas cópias alteradas do gene, uma de cada genitor. Com uma cópia, a pessoa é portadora.",
      "The disease only appears with two altered copies of the gene, one from each parent. With one copy, the person is a carrier.",
    ],
    more: [
      "Se pai e mãe são portadores no mesmo gene, cada filho tem 25% de chance de ser afetado, 50% de ser portador e 25% de não herdar.",
      "If the father and mother are carriers in the same gene, each child has a 25% chance of being affected, 50% of being a carrier and 25% of not inheriting it.",
    ],
    source: { label: "NHGRI", url: NHGRI("Recessive") },
  },
  portador: {
    term: ["Portador", "Carrier"], group: "Herança",
    short: [
      "Quem tem uma cópia de uma variante patogênica num gene recessivo. Em geral não tem sintomas, mas pode transmiti-la.",
      "Someone who has one copy of a pathogenic variant in a recessive gene. Usually has no symptoms, but can pass it on.",
    ],
    source: { label: "NHGRI", url: NHGRI("Carrier") },
  },
  poligenico: {
    term: ["Traço poligênico", "Polygenic trait"], group: "Genética básica",
    short: [
      "Característica influenciada por muitos genes de efeito pequeno, mais o ambiente (ex.: altura, cor da pele).",
      "A trait influenced by many genes of small effect, plus the environment (e.g. height, skin color).",
    ],
    more: [
      "Por isso um SNP isolado só indica tendência. Para estimar o efeito somado, usam-se escores poligênicos (PRS).",
      "That is why a single SNP only indicates a tendency. To estimate the combined effect, polygenic risk scores (PRS) are used.",
    ],
    source: { label: "MedlinePlus", url: "https://medlineplus.gov/genetics/understanding/mutationsanddisorders/complexdisorders/" },
  },
  trio: {
    term: "Trio", group: "Herança",
    short: [
      "Pai, mãe e filho genotipados juntos. É o desenho padrão para saber de qual genitor veio cada alelo.",
      "Father, mother and child genotyped together. It is the standard design to tell which parent each allele came from.",
    ],
    more: [
      "Com só um genitor, a origem sai por exclusão; com os dois, só fica ambígua quando os três são heterozigotos.",
      "With only one parent, the origin is found by exclusion; with both, it is only ambiguous when all three are heterozygous.",
    ],
    source: { label: "PLINK --mendel", url: "https://www.cog-genomics.org/plink/1.9/basic_stats#mendel" },
  },
  fase: {
    term: ["Fase", "Phase"], group: "Herança",
    short: [
      "Saber quais alelos estão no mesmo cromossomo (o que veio do pai e o que veio da mãe).",
      "Knowing which alleles sit on the same chromosome (what came from the father and what came from the mother).",
    ],
    more: [
      "Um chip não mede a fase diretamente: ela é deduzida pelos genótipos dos pais ou por métodos estatísticos (ex.: Beagle).",
      "A chip does not measure phase directly: it is inferred from the parents' genotypes or by statistical methods (e.g. Beagle).",
    ],
    source: { label: "NHGRI", url: NHGRI("Haplotype") },
  },
  denovo: {
    term: ["Variante de novo", "De novo variant"], group: "Herança",
    short: [
      "Variante presente no filho e ausente nos dois pais: surgiu no óvulo, no espermatozoide ou no embrião.",
      "A variant present in the child and absent in both parents: it arose in the egg, the sperm or the embryo.",
    ],
    more: [
      "Cada pessoa tem em média ~70 variantes de novo no genoma inteiro, e quase nenhuma cai numa posição de chip. Num microarranjo, um 'de novo' é quase sempre erro de genotipagem.",
      "Each person has on average ~70 de novo variants in the whole genome, and almost none fall on a chip position. On a genotyping array, a 'de novo' is almost always a genotyping error.",
    ],
    source: { label: "Jónsson et al., Nature 2017", url: "https://doi.org/10.1038/nature24018" },
  },
  // ---------------------------------------------------------------- farmacogenômica
  pgx: {
    term: ["Farmacogenômica", "Pharmacogenomics"], group: "Farmacogenômica",
    short: [
      "Estudo de como variantes genéticas mudam a resposta a medicamentos (eficácia, dose, efeitos adversos).",
      "The study of how genetic variants change the response to medications (efficacy, dose, adverse effects).",
    ],
    source: { label: "NHGRI", url: NHGRI("Pharmacogenomics") },
  },
  pgxnivel: {
    term: ["Nível de evidência PharmGKB", "PharmGKB evidence level"], group: "Farmacogenômica",
    short: [
      "1A (em diretriz clínica) é o mais forte; 4 é o mais fraco. Este app esconde o nível 4.",
      "1A (in a clinical guideline) is the strongest; 4 is the weakest. This app hides level 4.",
    ],
    source: { label: "PharmGKB", url: "https://www.pharmgkb.org/page/clinAnnLevels" },
  },
  estrela: {
    term: ["Alelo estrela (*)", "Star allele (*)"], group: "Farmacogenômica",
    short: [
      "Nome de um haplótipo de gene farmacogenético (ex.: CYP2C19*2). O par de alelos estrela forma o diplótipo.",
      "The name of a haplotype of a pharmacogene (e.g. CYP2C19*2). The pair of star alleles forms the diplotype.",
    ],
    more: [
      "O diplótipo define o fenótipo (metabolizador lento, normal, rápido) usado nas diretrizes CPIC.",
      "The diplotype defines the phenotype (poor, normal, rapid metabolizer) used in the CPIC guidelines.",
    ],
    source: { label: "PharmVar", url: "https://www.pharmvar.org/" },
  },
};

export const GLOSSARY: Record<string, GlossaryTerm> = Object.fromEntries(Object.entries(RAW).map(([k, r]) => [k, mk(r)]));

/**
 * Rótulos dos grupos, na ordem de exibição, no idioma atual. É um Proxy sobre a lista de chaves em português:
 * cada leitura de índice (inclusive via map/filter) devolve groupLabel(...), igual a GLOSSARY[k].group.
 */
export const GLOSSARY_GROUPS: readonly string[] = new Proxy([...GROUP_KEYS], {
  get(target, p, receiver) {
    const v = Reflect.get(target, p, receiver);
    return typeof p === "string" && /^\d+$/.test(p) ? groupLabel(v as GroupKey) : v;
  },
});
