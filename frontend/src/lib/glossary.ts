// Glossário da trilha de aprendizado: definições curtas em linguagem de iniciante + fonte oficial.

export interface GlossaryTerm {
  term: string;
  short: string;
  more?: string;
  source: { label: string; url: string };
  group: "Genética básica" | "Dados de chip" | "Anotação clínica" | "Herança" | "Farmacogenômica";
}

const NHGRI = (slug: string) => `https://www.genome.gov/genetics-glossary/${slug}`;

export const GLOSSARY: Record<string, GlossaryTerm> = {
  snp: {
    term: "SNP", group: "Genética básica",
    short: "Polimorfismo de nucleotídeo único: uma posição do genoma onde pessoas diferentes podem ter letras (bases) diferentes.",
    more: "É o tipo mais comum de variação genética. Um microarranjo mede centenas de milhares de SNPs escolhidos previamente.",
    source: { label: "NHGRI", url: NHGRI("Single-Nucleotide-Polymorphisms") },
  },
  rsid: {
    term: "rsID", group: "Genética básica",
    short: "Identificador de um SNP no dbSNP (ex.: rs1801133). É o mesmo em qualquer laboratório ou chip.",
    more: "Por isso é a chave usada para comparar pessoas e consultar bases como ClinVar, SNPedia e PharmGKB.",
    source: { label: "dbSNP (NCBI)", url: "https://www.ncbi.nlm.nih.gov/snp/docs/RefSNP_about/" },
  },
  alelo: {
    term: "Alelo", group: "Genética básica",
    short: "Cada versão possível de uma posição ou gene. Num SNP, cada letra possível (ex.: C ou T) é um alelo.",
    source: { label: "NHGRI", url: NHGRI("Allele") },
  },
  genotipo: {
    term: "Genótipo", group: "Genética básica",
    short: "O par de alelos que uma pessoa tem numa posição: um herdado do pai e outro da mãe (ex.: AG).",
    more: "O genótipo não tem ordem: AG e GA são a mesma coisa. Por isso o pipeline ordena as letras (normalização).",
    source: { label: "NHGRI", url: NHGRI("genotype") },
  },
  heterozigoto: {
    term: "Heterozigoto", group: "Genética básica",
    short: "Os dois alelos são diferentes (ex.: AG). Dosagem 1 do alelo variante.",
    source: { label: "NHGRI", url: NHGRI("heterozygous") },
  },
  homozigoto: {
    term: "Homozigoto", group: "Genética básica",
    short: "Os dois alelos são iguais (ex.: AA ou GG). Dosagem 0 ou 2 do alelo variante.",
    source: { label: "NHGRI", url: NHGRI("homozygous") },
  },
  hemizigoto: {
    term: "Hemizigoto", group: "Genética básica",
    short: "Só existe uma cópia daquele cromossomo: X e Y em homens (XY) e o DNA mitocondrial.",
    more: "O chip reporta uma letra só (ex.: 'C'). Um heterozigoto no X de um homem, fora da PAR, é biologicamente impossível.",
    source: { label: "NHGRI", url: NHGRI("Hemizygous") },
  },
  autossomo: {
    term: "Autossomo", group: "Genética básica",
    short: "Os cromossomos 1 a 22, que existem em duas cópias em todas as pessoas, independentemente do sexo.",
    source: { label: "NHGRI", url: NHGRI("Autosome") },
  },
  mt: {
    term: "DNA mitocondrial (MT)", group: "Genética básica",
    short: "Pequeno genoma circular das mitocôndrias. É herdado só da mãe.",
    source: { label: "NHGRI", url: NHGRI("Mitochondrial-DNA") },
  },
  par: {
    term: "PAR (região pseudoautossômica)", group: "Genética básica",
    short: "Pontas do X e do Y que são iguais entre si. Ali, homens têm duas cópias e podem ser heterozigotos.",
    source: { label: "GRC (NCBI)", url: "https://www.ncbi.nlm.nih.gov/grc/human" },
  },
  indel: {
    term: "Indel", group: "Genética básica",
    short: "Inserção ou deleção de uma ou mais bases. No chip aparece como I (inserção) e D (deleção).",
    more: "A codificação I/D dos chips é pouco confiável para indels raros: por isso o QC marca muitos como artefato.",
    source: { label: "NHGRI", url: NHGRI("Indel") },
  },
  exon: {
    term: "Éxon", group: "Genética básica",
    short: "Trecho do gene que fica no RNA maduro. Os éxons codificantes viram a proteína.",
    source: { label: "NHGRI", url: NHGRI("Exon") },
  },
  haplotipo: {
    term: "Haplótipo", group: "Herança",
    short: "Combinação de alelos de várias posições que estão no mesmo cromossomo e costumam ser herdadas juntas.",
    more: "Ex.: os alelos ε2/ε3/ε4 do APOE são haplótipos de dois SNPs (rs429358 e rs7412).",
    source: { label: "NHGRI", url: NHGRI("haplotype") },
  },
  // ---------------------------------------------------------------- dados de chip
  microarranjo: {
    term: "Microarranjo (chip de SNP)", group: "Dados de chip",
    short: "Lâmina com sondas que medem posições pré-definidas do genoma (~600 mil). Não lê o genoma inteiro.",
    more: "É barato e muito bom para SNPs comuns, mas erra bastante em variantes raras e não vê o que não foi desenhado no chip.",
    source: { label: "NHGRI", url: NHGRI("Microarray-Technology") },
  },
  sonda: {
    term: "Sonda", group: "Dados de chip",
    short: "Cada ponto do chip que mede uma posição. Tem um ID do fabricante (Affx-…, ilmnseq_rs…) além do rsID.",
    source: { label: "NHGRI", url: NHGRI("Microarray-Technology") },
  },
  callrate: {
    term: "Call rate", group: "Dados de chip",
    short: "Fração das sondas em que o equipamento conseguiu decidir o genótipo. '--' é uma sonda sem chamada.",
    more: "Acima de ~98% é bom. Em pesquisa, amostras com call rate baixo são descartadas (PLINK --mind).",
    source: { label: "PLINK", url: "https://www.cog-genomics.org/plink/1.9/filter" },
  },
  grch37: {
    term: "GRCh37 / hg19", group: "Dados de chip",
    short: "Versão do genoma humano de referência usada para dar as coordenadas (cromossomo:posição).",
    more: "A versão mais nova é a GRCh38. As posições mudam entre versões, então nunca misture as duas sem conversão (liftover).",
    source: { label: "GRC (NCBI)", url: "https://www.ncbi.nlm.nih.gov/grc/human" },
  },
  refalt: {
    term: "REF / ALT", group: "Dados de chip",
    short: "REF é a base do genoma de referência; ALT é a base alterada (a variante). Sempre na fita + do genoma.",
    source: { label: "Especificação VCF", url: "https://samtools.github.io/hts-specs/VCFv4.3.pdf" },
  },
  dosagem: {
    term: "Dosagem", group: "Dados de chip",
    short: "Número de cópias do alelo ALT no genótipo: 0, 1 ou 2. É o número que entra nas análises.",
    source: { label: "PLINK (formatos)", url: "https://www.cog-genomics.org/plink/2.0/formats" },
  },
  fita: {
    term: "Fita e complemento", group: "Dados de chip",
    short: "O DNA tem duas fitas. A pareia com T e C com G. Um chip pode reportar a fita oposta à da referência.",
    more: "Nesse caso o genótipo é complementado (A↔T, C↔G) antes de comparar com REF/ALT. É o problema REVC do Rosalind.",
    source: { label: "Rosalind REVC", url: "https://rosalind.info/problems/revc/" },
  },
  palindromico: {
    term: "SNP palindrômico", group: "Dados de chip",
    short: "SNP A/T ou C/G: o complemento tem as mesmas letras, então não dá para saber pela letra qual fita foi lida.",
    source: { label: "Illumina TOP/BOT", url: "https://www.illumina.com/documents/products/technotes/technote_topbot.pdf" },
  },
  falsopositivo: {
    term: "Falso-positivo de chip", group: "Dados de chip",
    short: "Variantes muito raras chamadas por microarranjo são frequentemente erros. Precisam de confirmação por sequenciamento.",
    source: { label: "Weedon et al., BMJ 2021", url: "https://www.bmj.com/content/372/n214" },
  },
  qc: {
    term: "QC da chamada", group: "Dados de chip",
    short: "Classificação deste app: confiável, confirmar (rara, precisa de sequenciamento) ou artefato provável.",
    more: "Veja o passo a passo de cada variante: ele mostra cada regra testada e qual disparou.",
    source: { label: "Weedon et al., BMJ 2021", url: "https://www.bmj.com/content/372/n214" },
  },
  // ---------------------------------------------------------------- anotação clínica
  clinvar: {
    term: "ClinVar", group: "Anotação clínica",
    short: "Base pública do NCBI que reúne interpretações clínicas de variantes enviadas por laboratórios.",
    source: { label: "ClinVar", url: "https://www.ncbi.nlm.nih.gov/clinvar/intro/" },
  },
  clnsig: {
    term: "Classificação (P / LP / VUS / B)", group: "Anotação clínica",
    short: "Patogênica, provavelmente patogênica, significado incerto (VUS), provavelmente benigna ou benigna.",
    more: "Segue os critérios ACMG/AMP (Richards et al., 2015). VUS não deve ser usada para decisão clínica.",
    source: { label: "ACMG/AMP 2015", url: "https://pubmed.ncbi.nlm.nih.gov/25741868/" },
  },
  estrelas: {
    term: "Estrelas de revisão", group: "Anotação clínica",
    short: "Medem a qualidade da evidência no ClinVar (0 a 4), não a gravidade. 0 = sem critério; 4 = diretriz prática.",
    source: { label: "ClinVar", url: "https://www.ncbi.nlm.nih.gov/clinvar/docs/review_status/" },
  },
  af: {
    term: "Frequência alélica (AF)", group: "Anotação clínica",
    short: "Proporção de cromossomos na população que carregam o alelo. Rara = abaixo de 1%.",
    more: "Este app usa ExAC e 1000 Genomes (vindos do ClinVar). A referência atual é o gnomAD, que tem frequências por população.",
    source: { label: "gnomAD", url: "https://gnomad.broadinstitute.org/help" },
  },
  consequencia: {
    term: "Consequência", group: "Anotação clínica",
    short: "Efeito previsto da variante no gene: missense (troca um aminoácido), nonsense (para a proteína), frameshift, splice…",
    source: { label: "Ensembl", url: "https://www.ensembl.org/info/genome/variation/prediction/predicted_data.html" },
  },
  hgvs: {
    term: "HGVS", group: "Anotação clínica",
    short: "Nomenclatura padrão de variantes. Ex.: NM_005957.5:c.665C>T descreve a troca no transcrito do MTHFR.",
    source: { label: "HGVS", url: "https://hgvs-nomenclature.org/" },
  },
  mane: {
    term: "Transcrito canônico (MANE)", group: "Anotação clínica",
    short: "Um gene tem vários transcritos. O MANE Select é o transcrito de referência acordado entre NCBI e Ensembl.",
    source: { label: "MANE (NCBI)", url: "https://www.ncbi.nlm.nih.gov/refseq/MANE/" },
  },
  penetrancia: {
    term: "Penetrância", group: "Anotação clínica",
    short: "Probabilidade de quem tem a variante desenvolver a doença. Variantes de risco (como APOE ε4) têm penetrância incompleta.",
    source: { label: "MedlinePlus", url: "https://medlineplus.gov/genetics/understanding/inheritance/penetranceexpressivity/" },
  },
  apoe: {
    term: "APOE", group: "Anotação clínica",
    short: "Gene da apolipoproteína E. O alelo ε4 aumenta o risco de Alzheimer tardio; ε2 está associado a risco menor.",
    source: { label: "MedlinePlus", url: "https://medlineplus.gov/genetics/gene/apoe/" },
  },
  eoad: {
    term: "EOAD", group: "Anotação clínica",
    short: "Alzheimer de início precoce (antes dos 65). As formas familiares são causadas por variantes em PSEN1, PSEN2 e APP.",
    source: { label: "MedlinePlus", url: "https://medlineplus.gov/genetics/condition/alzheimer-disease/" },
  },
  acmg: {
    term: "ACMG SF (achados secundários)", group: "Anotação clínica",
    short: "Lista de genes em que a ACMG recomenda relatar variantes patogênicas achadas por acaso, porque há prevenção ou tratamento.",
    more: "A versão 3.3 (2025) tem 84 genes: câncer hereditário, cardiopatias, alguns erros inatos do metabolismo e outros.",
    source: { label: "Miller et al., Genet Med 2023", url: "https://pmc.ncbi.nlm.nih.gov/articles/PMC10524344/" },
  },
  evidencia: {
    term: "Nível de evidência", group: "Anotação clínica",
    short: "Quão sólida é a associação de um marcador: forte (replicada, efeito claro), moderada (efeito pequeno) ou fraca (pouca ou conflitante).",
    more: "Definido para cada marcador em panels/*.yaml. É uma curadoria do projeto, inspirada nos níveis do PharmGKB e nas estrelas do ClinVar.",
    source: { label: "PharmGKB — níveis", url: "https://www.pharmgkb.org/page/clinAnnLevels" },
  },
  // ---------------------------------------------------------------- herança
  mendel: {
    term: "Herança mendeliana", group: "Herança",
    short: "Cada pessoa recebe um alelo de cada genitor em cada autossomo.",
    more: "Se o pai é AA, o filho tem obrigatoriamente pelo menos um A. É o problema IPRB do Rosalind.",
    source: { label: "NHGRI", url: NHGRI("Mendelian-Inheritance") },
  },
  erromendeliano: {
    term: "Erro mendeliano", group: "Herança",
    short: "Genótipos de genitor e filho impossíveis pela herança (ex.: pai AA, filho GG). Indica erro de chip ou de fita.",
    more: "No trio, também conta quando nenhuma combinação de um alelo do pai com um da mãe forma o genótipo do filho.",
    source: { label: "PLINK --mendel", url: "https://www.cog-genomics.org/plink/1.9/basic_stats#mendel" },
  },
  ibs: {
    term: "IBS (identidade por estado)", group: "Herança",
    short: "Quantos alelos duas pessoas compartilham numa posição: IBS0, IBS1 ou IBS2. Genitor e filho nunca têm IBS0.",
    source: { label: "PLINK", url: "https://www.cog-genomics.org/plink/1.9/distance" },
  },
  recessivo: {
    term: "Herança recessiva", group: "Herança",
    short: "A doença só aparece com duas cópias alteradas do gene, uma de cada genitor. Com uma cópia, a pessoa é portadora.",
    more: "Se pai e mãe são portadores no mesmo gene, cada filho tem 25% de chance de ser afetado, 50% de ser portador e 25% de não herdar.",
    source: { label: "NHGRI", url: NHGRI("Recessive") },
  },
  portador: {
    term: "Portador", group: "Herança",
    short: "Quem tem uma cópia de uma variante patogênica num gene recessivo. Em geral não tem sintomas, mas pode transmiti-la.",
    source: { label: "NHGRI", url: NHGRI("Carrier") },
  },
  poligenico: {
    term: "Traço poligênico", group: "Genética básica",
    short: "Característica influenciada por muitos genes de efeito pequeno, mais o ambiente (ex.: altura, cor da pele).",
    more: "Por isso um SNP isolado só indica tendência. Para estimar o efeito somado, usam-se escores poligênicos (PRS).",
    source: { label: "MedlinePlus", url: "https://medlineplus.gov/genetics/understanding/mutationsanddisorders/complexdisorders/" },
  },
  trio: {
    term: "Trio", group: "Herança",
    short: "Pai, mãe e filho genotipados juntos. É o desenho padrão para saber de qual genitor veio cada alelo.",
    more: "Com só um genitor, a origem sai por exclusão; com os dois, só fica ambígua quando os três são heterozigotos.",
    source: { label: "PLINK --mendel", url: "https://www.cog-genomics.org/plink/1.9/basic_stats#mendel" },
  },
  fase: {
    term: "Fase", group: "Herança",
    short: "Saber quais alelos estão no mesmo cromossomo (o que veio do pai e o que veio da mãe).",
    more: "Um chip não mede a fase diretamente: ela é deduzida pelos genótipos dos pais ou por métodos estatísticos (ex.: Beagle).",
    source: { label: "NHGRI", url: NHGRI("Haplotype") },
  },
  denovo: {
    term: "Variante de novo", group: "Herança",
    short: "Variante presente no filho e ausente nos dois pais: surgiu no óvulo, no espermatozoide ou no embrião.",
    more: "Cada pessoa tem em média ~70 variantes de novo no genoma inteiro, e quase nenhuma cai numa posição de chip. Num microarranjo, um 'de novo' é quase sempre erro de genotipagem.",
    source: { label: "Jónsson et al., Nature 2017", url: "https://doi.org/10.1038/nature24018" },
  },
  // ---------------------------------------------------------------- farmacogenômica
  pgx: {
    term: "Farmacogenômica", group: "Farmacogenômica",
    short: "Estudo de como variantes genéticas mudam a resposta a medicamentos (eficácia, dose, efeitos adversos).",
    source: { label: "NHGRI", url: NHGRI("Pharmacogenomics") },
  },
  pgxnivel: {
    term: "Nível de evidência PharmGKB", group: "Farmacogenômica",
    short: "1A (em diretriz clínica) é o mais forte; 4 é o mais fraco. Este app esconde o nível 4.",
    source: { label: "PharmGKB", url: "https://www.pharmgkb.org/page/clinAnnLevels" },
  },
  estrela: {
    term: "Alelo estrela (*)", group: "Farmacogenômica",
    short: "Nome de um haplótipo de gene farmacogenético (ex.: CYP2C19*2). O par de alelos estrela forma o diplótipo.",
    more: "O diplótipo define o fenótipo (metabolizador lento, normal, rápido) usado nas diretrizes CPIC.",
    source: { label: "PharmVar", url: "https://www.pharmvar.org/" },
  },
};

export const GLOSSARY_GROUPS = ["Genética básica", "Dados de chip", "Anotação clínica", "Herança", "Farmacogenômica"] as const;
