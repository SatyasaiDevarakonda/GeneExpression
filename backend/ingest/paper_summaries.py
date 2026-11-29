"""Hand-written section summaries of the two papers and of the project, added to the corpus by build_corpus.py.

Why: the PDFs are two-column, so extracted page chunks cut procedures in half and interleave unrelated sections; a
general question ("what methodology did the paper use?") then matches no single chunk. Each entry below is a complete,
self-contained section written from the paper text (page numbers in the text). Notes starting "App note:" are
observations made while summarising and are not claims of the authors. The team should verify these against the PDFs;
edit this file and re-run build_corpus.py + build_index.py to correct anything.

key -> (citation label, tier, title, text). Labels must be unique and must not contain [ ] or parentheses.
The primer table is built separately from the PDF by build_corpus.py (key "iv_primers").
"""

IV = "Natesan et al., Cell Biochemistry and Biophysics 2025, in-vitro paper"
RV = "Natesan et al., Molecular Genetics and Genomics 2026, review paper"

SECTIONS = {
    "project_overview": ("Project overview", "A", "About this project: OSCC Gene Explorer", """\
About this project (OSCC Gene Explorer). It is a research dashboard and cited chatbot about gene expression after \
chemotherapy in oral squamous cell carcinoma (OSCC).
It combines: (1) the team's gene sheet with 54 genes, their background role and their expected status after \
chemotherapy; (2) the team's in-vitro paper, which treated KB oral cancer cells with docetaxel (DTX) and methotrexate \
(MTX) and measured 29 of the genes by RT-PCR; (3) the team's review paper on gene expression, epigenetic changes and \
therapy challenges in head and neck squamous cell carcinoma (HNSCC).
Parts of the website: Overview, Gene table, Expression response, Pathways, Network, Drug study, Drug prediction (ranks \
drugs from entered Ct values using a separate prediction server, with an AI explanation), Literature, Chatbot and About.
It is for research use only and is not medical advice."""),

    "iv_overview": ("In-vitro paper: overview", "A", "In-vitro paper summary: aim, design and main findings", f"""\
What the in-vitro paper is about, its aim and main findings ({IV}; pages 1-2).
Title: In-silico and In-vitro Gene Expression Analysis on Docetaxel and Methotrexate-induced Cytotoxicity in Oral \
Cancer Cell Line.
Background and gap: oral cancer is a major health burden; there are limited reports on docetaxel (DTX) and \
methotrexate (MTX) used alone (as monotherapy) against oral cancer.
Aim: to evaluate the therapeutic potential of DTX and MTX against oral cancer by combining computer (in-silico) and \
laboratory (in-vitro) approaches.
Design: (1) in-silico analysis of drug target genes, protein interaction networks and enriched pathways; (2) \
experiments on the KB cell line: MTT viability assay, RT-PCR of 29 genes, wound healing, colony formation, DNA \
fragmentation and western blot.
Main findings: the authors report that both drugs raised apoptotic and tumour suppressor genes and lowered many \
oncogene, drug transporter, growth factor, cell cycle and signal transduction genes (values differ by drug and gene, \
and PTEN fell; see Fig. 6); both reduced cell \
migration and colony formation and increased DNA fragmentation and caspase proteins. The authors conclude DTX showed \
the stronger cytotoxic effect."""),

    "iv_methods": ("In-vitro methods: overview", "A", "In-vitro paper methodology overview: all materials and methods", f"""\
Methodology of the in-vitro paper: all materials and methods in order ({IV}; pages 2-6).
1. Chemicals: docetaxel (TCI Chemicals) and methotrexate (SRL Chemicals); 100 mM stocks in 0.5% DMSO, diluted in \
culture medium.
2. In-silico analysis: DisGeNET, SwissTargetPrediction, Venny 2.1.0, ShinyGO 0.80 (KEGG, GO and functional \
enrichment), STRING protein interaction networks, Cytoscape CytoHubba hub genes, and pkCSM for ADMET.
3. Cell culture: KB cells from NCCS Pune, in DMEM with 10% FBS and 1% penicillin-streptomycin, 37 C, 5% CO2.
4. MTT cell viability assay: 24 h with a range of doses of each drug, to find the IC50.
5. RNA isolation (TRIzol), reverse transcription to cDNA and real-time PCR at the IC50 doses, normalised to \
beta-actin; fold change by the delta-delta-Ct method.
6. Scratch (wound healing) assay for cell migration at 0, 6 and 24 h.
7. Colony formation assay over 8 days.
8. DNA fragmentation assay on a 2% agarose gel to confirm apoptosis.
9. Protein isolation, Bradford estimation and western blotting for caspases 3, 7 and 9.
10. Statistics: experiments in triplicate, mean +/- SD, Student's t-test (GraphPad Prism 10.4.1), P < 0.05 significant."""),

    "iv_insilico": ("In-vitro methods: in-silico analysis", "A", "In-silico (computer) method and tools", f"""\
In-silico (computer analysis) method ({IV}; pages 2-3).
1. Genes deregulated in OSCC were identified using DisGeNET.
2. Target genes of DTX and MTX were predicted with the SwissTargetPrediction database.
3. Genes shared between OSCC and each drug's targets were found with Venny 2.1.0.
4. The shared genes plus other relevant OSCC genes went into KEGG pathway, Gene Ontology (GO) and functional \
enrichment analysis with ShinyGO 0.80.
5. Protein-protein interaction (PPI) networks were built with the STRING database.
6. Networks were analysed with CytoHubba, a Cytoscape 3 plugin; key (hub) genes were ranked by maximum neighbourhood \
component (MNC), edge percolated component (EPC), eccentricity and degree.
7. ADMET (absorption, distribution, metabolism, excretion, toxicity) of both drugs was predicted with pkCSM."""),

    "iv_mtt": ("In-vitro methods: cell culture and MTT assay", "A", "Cell culture and MTT cell viability assay procedure", f"""\
Cell culture and MTT cell viability assay procedure ({IV}; page 3).
Cell culture: the KB cell line came from the National Center for Cell Science (NCCS), Pune. The paper says recent \
studies have used KB cells as a model for oral cancer. Cells were grown in DMEM with 10% fetal bovine serum and 1% \
penicillin and streptomycin, at 37 C with 5% CO2.
MTT assay:
1. Seed 6000 cells per well in a 96-well plate; incubate at 37 C until 70-80% confluent.
2. Treat for 24 h with DTX (1.562, 3.125, 6.25, 12.5, 25, 50 nM) or MTX (25, 50, 100, 150, 200, 250 uM).
3. Remove the medium, add 20 uL of 5 mg/mL MTT per well and incubate at 37 C.
4. After 4 h add 100 uL DMSO to dissolve the formazan crystals.
5. Read absorbance at 570 nm (BioTek Synergy H1 microplate reader).
Cell viability (%) = (A570 test - A570 blank) / (A570 control - A570 blank) x 100.
The IC50 was calculated and viability analysed with GraphPad Prism 10.4.1.
Result: IC50 was 6.25 nM for DTX and 100 uM for MTX."""),

    "iv_rtpcr": ("In-vitro methods: RT-PCR", "A", "RT-PCR procedure: RNA isolation, cDNA, real-time PCR, fold change", f"""\
How the RT-PCR test was done, and how the gene expression values (fold changes) were produced ({IV}; pages 3 and 15).
1. Seed 3 x 10^5 KB cells per well in a 6-well plate.
2. Treat for 24 h at the IC50 of DTX (6.25 nM) or MTX (100 uM).
3. RNA isolation: total RNA by the TRIzol method (TaKaRa).
4. RNA quantity and purity checked with a NanoDrop 2000/2000c spectrophotometer.
5. Reverse transcription: 1 ug RNA to cDNA with the PrimeScript RT Reagent Kit (TaKaRa); 37 C for 10 min, then 81 C \
for 5 s, on a Bio-Rad CFX Opus 96.
6. Real-time PCR: TB Green Premix Ex Taq II kit (Tli RNase H plus, TaKaRa) on the Bio-Rad CFX Opus 96.
7. Cycling: 95 C for 3 min (initial denaturation); then 95 C for 15 s and 52-60 C for 1 min (annealing), 39 cycles; \
melt curve 65 C for 5 s and finally 95 C for 50 s.
8. Normalisation: beta-actin as internal (housekeeping) control.
9. Calculation: delta-delta-Ct method; results as fold change compared with the untreated control (control = 1.0).
10. Statistics: mean +/- SD of three independent experiments; unpaired two-tailed Student's t-test.
Genes: 29 genes from apoptosis, oncogene, tumour suppressor, drug transporter, cell cycle, DNA repair, growth factor \
and signal transduction groups; primer sequences are in Table 1.
App note: the paper text gives no raw Ct values or individual replicate readings."""),

    "iv_scratch_colony": ("In-vitro methods: wound healing and colony formation", "A",
                          "Scratch wound healing and colony formation assay procedures", f"""\
Scratch (wound healing) assay and colony formation (clonogenic) assay procedures ({IV}; pages 3 and 5).
Scratch assay, to study cell migration:
1. Seed 3 x 10^5 KB cells per well in a 6-well plate until 80% confluent.
2. Scratch the monolayer with a sterile 10 uL pipette tip.
3. Treat with the IC50 of DTX or MTX.
4. Photograph at 0, 6 and 24 h (Nikon Eclipse Ts2 inverted microscope); analyse with ImageJ.
5. Wound closure (%) = (scratch width at 0 h - scratch width at time t) / scratch width at 0 h x 100.
Colony formation assay:
1. Seed 1000 KB cells per well in a 6-well plate; keep overnight at 37 C, 5% CO2.
2. Treat for 24 h with 0.9 nM DTX or 14.2 uM MTX.
3. Replace with fresh medium and keep the cells for 8 days.
4. Fix with 4% paraformaldehyde (10 min), stain with 0.5% crystal violet (30 min), wash with water and air dry.
5. Photograph and count colonies with ImageJ.
Formulas as printed: plating efficiency = colonies formed / cells seeded x 100%; surviving fraction = (colonies formed \
after treatment / cells seeded) x plating efficiency."""),

    "iv_dnafrag": ("In-vitro methods: DNA fragmentation assay", "A", "DNA fragmentation assay procedure", f"""\
DNA fragmentation (DNA ladder) assay procedure, used to confirm apoptosis ({IV}; page 5).
1. Seed 0.3 x 10^6 KB cells per well in a 6-well plate; at 80% confluency treat with the IC50 of DTX or MTX for 24 h.
2. Remove medium, wash twice with cold PBS, collect cells by centrifuging at 8000 rpm for 10 min.
3. Lyse with 600 uL lysis buffer (10 mM Tris-Cl pH 8.0, 1 mM EDTA pH 8.0, 0.1% SDS).
4. Add 3 uL of 4 mg/mL DNase-free RNase; incubate at 37 C for 15 min.
5. Add 3 uL Proteinase K; incubate at 55 C for 3 h.
6. Add 200 uL potassium acetate solution, mix, centrifuge at 12000 rpm for 3 min at 4 C.
7. Move the supernatant to a fresh tube, add 600 uL isopropanol, precipitate DNA at 12000 rpm for 10 min.
8. Wash the pellet with 70% ethanol, centrifuge at 12000 rpm for 10 min, air dry, dissolve in 50 uL TE buffer.
9. Run on a 2% agarose gel with ethidium bromide and view on a UV transilluminator."""),

    "iv_western": ("In-vitro methods: protein isolation and western blot", "A",
                   "Protein isolation, Bradford assay and western blotting procedure", f"""\
Western blot procedure, including protein isolation and estimation ({IV}; pages 5-6 and 22).
1. Seed 0.3 x 10^6 KB cells per well in a 6-well plate; treat with the IC50 of DTX or MTX for 24 h.
2. Remove medium, wash with ice-cold PBS, add 250 uL RIPA buffer (per 1 mL: 10 uL each of protease inhibitor cocktail, \
10 mM PMSF, 10 mM sodium fluoride and 10 mM sodium orthovanadate).
3. Scrape cells into fresh tubes, lyse with a syringe on ice, centrifuge at 10,000 rpm for 20 min, keep the supernatant.
4. Measure protein by Bradford assay (5 uL sample plus 250 uL 1X Bradford reagent, absorbance at 590 nm).
5. Separate 30 ug protein on a 10% SDS-PAGE gel and transfer to a nitrocellulose membrane.
6. Block with 5% non-fat milk in TBS-Tween for 1 h at room temperature; wash three times with TBST for 5 min.
7. Incubate with primary antibody overnight at 4 C; wash three times.
8. Incubate with secondary antibody for 1 h at room temperature.
9. Detect by chemiluminescence (femto LUCENT PLUS HRP, G-Biosciences) on a Bio-Rad ChemiDoc XRS.
Targets: caspases 3, 7 and 9, with beta-actin as loading control; bands analysed with ImageJ."""),

    "iv_stats": ("In-vitro methods: statistics", "A", "Statistical analysis, replicates and significance stars", f"""\
Statistical analysis in the in-vitro paper ({IV}; pages 6 and 15).
Experiments were performed in triplicate and results are mean +/- standard deviation. Groups were compared with \
Student's t-test (figure legends: unpaired, two-tailed) in GraphPad Prism 10.4.1. P < 0.05 is significant. In Fig. 6: \
* p<0.05, ** p<0.01, *** p<0.001, **** p<0.0001; ns means not significant.
The paper's data availability statement says: "No datasets were generated or analysed during the current study." """),

    "iv_results": ("In-vitro paper: laboratory results", "A", "Laboratory results and findings of the in-vitro paper", f"""\
Results and findings of the laboratory experiments ({IV}; pages 13-22).
Cell viability (MTT): both drugs significantly reduced KB cell growth after 24 h; IC50 6.25 nM for DTX and 100 uM \
for MTX.
Gene expression (RT-PCR, 29 genes): apoptotic genes BAX, CASP3 and CASP9 and the tumour suppressors TP53, RB1 and \
BRCA1 rose (not all significantly), while the tumour suppressor PTEN, the anti-apoptotic gene BCL2 and many oncogene, \
signal transduction, cell cycle and DNA repair genes fell (the DNA repair genes ATM, XPC and MSH2 rose). The exact \
direction depends on the drug and gene; use the Fig. 6 values for each gene. TP53 and RB1 did not change \
significantly with DTX; CDKN1A and AURKA did not change significantly with MTX.
Wound healing: migration was significantly lower with both drugs at 6 and 24 h.
Colony formation: DTX (0.9 nM) and MTX (14.2 uM) reduced the number of colonies and the surviving fraction.
DNA fragmentation: control DNA stayed intact; treated cells showed a ladder pattern, indicating apoptosis.
Western blot: the results text reports increased caspase 3, 7 and 9 after treatment, but also says that with MTX \
caspases 3 and 7 increased while caspase 9 showed no difference."""),

    "iv_insilico_results": ("In-vitro paper: in-silico results", "A",
                            "In-silico results: overlapping genes, pathways, hub genes and ADMET", f"""\
Results of the computer (in-silico) analysis ({IV}; pages 6-14).
Genes: DisGeNET gave 773 OSCC-related deregulated genes and SwissTargetPrediction 82 drug target genes; 18 genes \
overlapped between OSCC and DTX and 18 between OSCC and MTX. With 25 more genes from the literature, 43 genes were \
analysed.
Enriched pathways: both lists were enriched in cancer-related pathways, including bladder cancer, pancreatic cancer, \
platinum drug resistance, EGFR tyrosine kinase inhibitor resistance and pathways in cancer; the MTX table also lists \
apoptosis and PI3K-Akt signalling. The PPI network involved stress and radiation response, DNA repair, apoptotic \
signalling and cell cycle regulation.
Top hub genes by degree: DTX: EGFR 37, TP53 36, MYC 32, PTEN 31, BCL2 31, CASP3 30, PARP1 30, SRC 30, TNF 29. \
MTX: TP53 36, MYC 31, ATM 30, PARP1 30, BRCA1 29.
ADMET: DTX had higher predicted intestinal absorption (63.437%) than MTX (19.358%); both had poor water solubility, \
are P-glycoprotein substrates and CYP3A4 substrates, and had low blood-brain barrier permeability. DTX also inhibits \
P-glycoprotein I and II and CYP3A4. Fraction unbound was higher for MTX (0.405) than DTX (0.099); total clearance was \
slightly higher for MTX. Both were predicted non-AMES-toxic, not hERG I inhibitors, and hepatotoxic; DTX was predicted \
to inhibit hERG II, and its maximum tolerated dose was lower. The authors say DTX had better absorption and \
distribution but side effects including hepatotoxicity and possible cardiotoxicity."""),

    "iv_conclusion": ("In-vitro paper: conclusion and limitations", "A",
                      "Discussion, conclusion, limitations and future work of the in-vitro paper", f"""\
Discussion, conclusion, limitations and future work ({IV}; pages 19-23).
Conclusion: both drugs reduced cancer cell proliferation and induced caspase-mediated apoptosis. The authors present \
a direct comparison of DTX and MTX as single drugs for OSCC and conclude DTX showed better efficacy than MTX, even at \
nanomolar concentrations, in line with their in-silico analysis.
Gene-specific view (authors): DTX mainly affected oncogenes, cell cycle checkpoints, growth factors and signal \
transduction genes, while MTX affected DNA repair genes and tumour suppressors; they say the drugs have distinct modes \
of action and that drug choice should consider the tumour's gene expression.
Cautions the authors raise: DTX is associated with significant side effects and toxicity, so finding the optimal dose \
is essential.
Limitations stated by the authors: all experiments were in 2D cell culture; the real tumour environment is three \
dimensional with stromal and immune cells, so 3D culture is more physiologically relevant. They state that extensive \
molecular investigations are still needed.
App note: the experiments used one cell line (KB); the methods describe no animal or patient samples, so the results \
should not be applied to patient treatment."""),

    "iv_info": ("In-vitro paper: authors and publication details", "A",
                "Authors, journal, DOI, institutions and funding of the in-vitro paper", """\
Publication details of the in-vitro paper (pages 1 and 23).
Authors: Maheshvare Natesan, Rubin Nishanth Armstrong, Krithika Narayanan, Brindha G.R, Devipriya Nagarajan, Arpit \
Sikri, Rekha Arcot, Muthu Thiruvengadam, Naiyf S Alharbi.
Journal: Cell Biochemistry and Biophysics; DOI 10.1007/s12013-025-01901-4; accepted 12 September 2025.
Institutions include SASTRA Deemed University (Thanjavur, India), Konkuk University (Seoul) and King Saud University.
Funding: IITM Pravartak (PRA23-24006BRIN), SASTRA TRR fund, King Saud University Researchers Supporting Project \
(ORF-2025-70) and the KU Research Professor Program.
Conflict of interest: the authors declare none. Data availability: "No datasets were generated or analysed during the \
current study." """),

    "iv_inconsistencies": ("In-vitro paper: points to verify", "A",
                           "Inconsistencies and possible errors in the in-vitro paper to verify", """\
App note: points in the in-vitro paper that disagree with each other and should be verified with the authors.
1. Western blot (page 19): the text reports increases in caspases 3, 7 and 9, but also says MTX showed no difference \
in caspase 9.
2. Page 14 names ABCB1 as a downregulated drug transporter, while Fig. 6 data and the primer table list ABCG2.
3. Page 15 writes "CK2" among cell cycle regulators, while Fig. 6 and the primer table list CDK2.
4. The results text lists XPC, MSH2 and CDKN1A among downregulated genes, while the Fig. 6 values show XPC and MSH2 \
increased, and CDKN1A increased with DTX.
5. Page 21 says tumour suppressor genes showed no difference after DTX, while the Fig. 6 values show BRCA1 changed \
significantly with DTX (TP53 and RB1 did not).
6. DTX total clearance is 0.296 in the text but -0.296 in the ADMET table.
7. The printed surviving fraction formula multiplies by plating efficiency; the team should check it.
8. The cell culture section describes KB cells as "KERATIN-forming tumor cell line HeLa" while using them as an oral \
cancer model; the cell line's identity should be confirmed.
9. The team's sheet expects PTEN to be upregulated, but Fig. 6 shows it lower with both drugs."""),

    "rv_overview": ("Review paper: overview and method", "B", "Review paper summary: aim, scope and literature search", f"""\
What the review paper is about, its aim, scope and method ({RV}; pages 1-3).
Title: Unraveling the molecular landscape: an overview on gene expression, epigenetic alterations, and therapeutic \
challenges in head and neck squamous cell carcinoma. Authors: Maheshvare Natesan, Suma Mohan, Brindha GR, Devipriya \
Nagarajan. DOI 10.1007/s00438-026-02413-3; accepted 17 March 2026.
Aim: to give a broad overview of the molecular landscape of HNSCC: key genetic alterations, epigenetic regulation and \
therapy challenges.
Method: a literature review using PubMed and Google Scholar covering 280 articles.
Scope: deregulated signalling pathways; epigenetic changes and epigenetic therapies; chemotherapy, radiotherapy and \
radioimmunotherapy; therapy resistance; immunotherapy biomarkers; conclusion and future directions.
Background: HNSCC includes cancers of the oral cavity, lips, nasal cavity, salivary glands, pharynx and larynx. The \
review cites about 940,000 new cases and 480,000 deaths a year (GLOBOCAN 2022); main factors include tobacco, alcohol, \
betel nut chewing and HPV infection."""),

    "rv_pathways": ("Review paper: signalling pathways and HPV status", "B",
                    "Deregulated signalling pathways and HPV-positive versus HPV-negative HNSCC", f"""\
Deregulated signalling pathways in HNSCC and HPV-positive versus HPV-negative differences ({RV}; pages 1-12).
Pathways discussed: PI3K/AKT/mTOR, Ras/Raf/MEK/ERK, Wnt/beta-catenin, Notch, Hedgehog, Hippo-YAP/TAZ and JAK/STAT, \
plus cross-talk and shared driver genes. These contribute to tumour initiation, progression and therapy resistance.
PI3K/AKT/mTOR controls cell growth, survival and proliferation; PTEN restrains it. Frequent HNSCC changes include \
PIK3CA mutations, PTEN loss and CDKN2A inactivation; PTEN loss and PIK3CA or RAS alterations can cause resistance to \
cetuximab.
HPV-positive HNSCC: driven by viral E6 and E7 proteins, which disrupt TP53 and RB1; frequent PIK3CA mutations, TRAF3 \
loss and E2F1 amplification.
HPV-negative HNSCC: mainly linked to tobacco, alcohol and environmental factors; frequent mutations in TP53 (over \
80%), CDKN2A, NOTCH1, HRAS and CASP8."""),

    "rv_epigenetics": ("Review paper: epigenetic changes", "B",
                       "Epigenetic alterations: DNA methylation, histone modification, non-coding RNA", f"""\
Epigenetic alterations in HNSCC covered by the review ({RV}; pages 1-3 and 12-18).
Three main mechanisms: DNA methylation changes, histone modifications and regulation by non-coding RNAs (such as \
microRNAs). Epigenetic regulation is often disrupted in HNSCC and contributes to tumour development and progression.
Examples: histone deacetylases (HDACs) are frequently overexpressed and can silence tumour suppressor genes; the \
histone methyltransferase KMT2D is a potential driver gene in OSCC; several microRNAs are silenced or deregulated.
The review also discusses epigenetic treatment strategies under clinical investigation. Its Tables 2A and 2B list \
epigenetically deregulated genes and microRNA changes."""),

    "rv_resistance": ("Review paper: treatment and resistance", "B",
                      "Current therapies, therapy resistance mechanisms in HNSCC", f"""\
Current treatment and therapy resistance in HNSCC according to the review ({RV}; pages 17-23).
Treatment: surgery is first line; chemotherapy is a cornerstone for locally advanced, unresectable or metastatic \
disease, with drugs such as cisplatin, 5-fluorouracil, docetaxel, cetuximab, methotrexate and the TPF combination; \
radiotherapy, immunotherapy, targeted therapy and radioimmunotherapy are also covered.
Chemotherapy resistance can be intrinsic (cancer stem cells, increased drug efflux, over-active PI3K/AKT, NF-kB and \
Notch) or acquired (target mutations, EMT-related genes, and epigenetic changes). Tumour heterogeneity, hypoxia, \
immune suppression, redox imbalance and metabolic reprogramming also contribute; resistance arises from connected \
networks rather than a single gene. Table 3 lists genes linked to resistance to specific drugs.
Radiotherapy resistance involves cancer stem cells, EMT, hypoxia, redox imbalance and pro-survival pathways."""),

    "rv_conclusion": ("Review paper: conclusion and future directions", "B",
                      "Conclusion, challenges and future directions of the review paper", f"""\
Conclusion and future directions of the review ({RV}; page 24).
Better molecular understanding has not yet removed major problems: toxicity and resistance to chemotherapy and \
radiotherapy, recurrence, limited long-term response to newer therapies, difficulty balancing efficacy and toxicity in \
combinations, and high cost of targeted therapy and immunotherapy.
The review highlights the need to understand genetic and epigenetic changes, deregulated pathways and resistance \
mechanisms, and points to targeted therapy (EGFR and PI3K/AKT inhibitors), immunotherapy (PD-1 and PD-L1 checkpoint \
inhibitors), mRNA vaccines, CRISPR gene editing and photothermal therapy as promising. It suggests multi-omics \
integration, AI and machine learning analysis, functional validation and personalised treatment as future work."""),
}
