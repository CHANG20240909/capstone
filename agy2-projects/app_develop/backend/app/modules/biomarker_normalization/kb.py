"""Static knowledge base (KB) for biomarker normalization.

This module provides curated, in-memory alias-to-standard mappings for
clinically important oncology biomarkers. It serves as the fastest (Tier-1)
lookup layer, avoiding external network calls for well-known genes and variants.

Structure of each KB entry:
  - key : lowercase alias / synonym (including Korean names)
  - value: dict with
      standard_gene_symbol : HGNC approved symbol
      clinical_alias       : comma-separated clinical shorthand labels
      alteration_types     : list of expected alteration types for this gene
      synonyms_for_search  : list of additional search aliases
"""

from typing import Dict, Any, List

# ---------------------------------------------------------------------------
# Type alias
# ---------------------------------------------------------------------------
BiomarkerEntry = Dict[str, Any]

# ---------------------------------------------------------------------------
# Core oncology biomarker knowledge base
# Aliases are all lowercased for case-insensitive lookup.
# ---------------------------------------------------------------------------
BIOMARKER_KB: Dict[str, BiomarkerEntry] = {
    # ------------------------------------------------------------------ EGFR
    "egfr": {
        "standard_gene_symbol": "EGFR",
        "clinical_alias": "EGFR",
        "alteration_types": ["mutation", "amplification", "deletion", "overexpression"],
        "synonyms_for_search": ["EGFR", "ErbB-1", "HER1", "epidermal growth factor receptor"],
    },
    "erbb1": {
        "standard_gene_symbol": "EGFR",
        "clinical_alias": "EGFR",
        "alteration_types": ["mutation", "amplification"],
        "synonyms_for_search": ["EGFR", "ErbB-1", "HER1"],
    },
    "her1": {
        "standard_gene_symbol": "EGFR",
        "clinical_alias": "EGFR",
        "alteration_types": ["mutation", "amplification"],
        "synonyms_for_search": ["EGFR", "ErbB-1", "HER1"],
    },
    "상피세포성장인자수용체": {
        "standard_gene_symbol": "EGFR",
        "clinical_alias": "EGFR",
        "alteration_types": ["mutation", "amplification"],
        "synonyms_for_search": ["EGFR", "HER1"],
    },
    # EGFR common mutations
    "egfr l858r": {
        "standard_gene_symbol": "EGFR",
        "clinical_alias": "EGFR L858R",
        "alteration_types": ["point_mutation"],
        "synonyms_for_search": ["EGFR p.L858R", "EGFR exon 21"],
    },
    "egfr exon19del": {
        "standard_gene_symbol": "EGFR",
        "clinical_alias": "EGFR exon19del",
        "alteration_types": ["deletion"],
        "synonyms_for_search": ["EGFR exon 19 deletion", "EGFR del19"],
    },
    "egfr del19": {
        "standard_gene_symbol": "EGFR",
        "clinical_alias": "EGFR exon19del",
        "alteration_types": ["deletion"],
        "synonyms_for_search": ["EGFR exon 19 deletion"],
    },
    "egfr t790m": {
        "standard_gene_symbol": "EGFR",
        "clinical_alias": "EGFR T790M",
        "alteration_types": ["point_mutation"],
        "synonyms_for_search": ["EGFR p.T790M", "resistance mutation"],
    },
    # ---------------------------------------------------------------- PD-L1
    "pd-l1": {
        "standard_gene_symbol": "CD274",
        "clinical_alias": "PD-L1",
        "alteration_types": ["overexpression", "amplification"],
        "synonyms_for_search": ["CD274", "PD-L1", "B7-H1", "PDL1"],
    },
    "pdl1": {
        "standard_gene_symbol": "CD274",
        "clinical_alias": "PD-L1",
        "alteration_types": ["overexpression", "amplification"],
        "synonyms_for_search": ["CD274", "PD-L1", "B7-H1"],
    },
    "cd274": {
        "standard_gene_symbol": "CD274",
        "clinical_alias": "PD-L1",
        "alteration_types": ["overexpression", "amplification"],
        "synonyms_for_search": ["PD-L1", "B7-H1", "PDL1"],
    },
    "b7-h1": {
        "standard_gene_symbol": "CD274",
        "clinical_alias": "PD-L1",
        "alteration_types": ["overexpression"],
        "synonyms_for_search": ["PD-L1", "CD274"],
    },
    "pd-l1 tps": {
        "standard_gene_symbol": "CD274",
        "clinical_alias": "PD-L1 TPS",
        "alteration_types": ["expression_score"],
        "synonyms_for_search": ["PD-L1 tumor proportion score", "TPS"],
    },
    "pd-l1 cps": {
        "standard_gene_symbol": "CD274",
        "clinical_alias": "PD-L1 CPS",
        "alteration_types": ["expression_score"],
        "synonyms_for_search": ["PD-L1 combined positive score", "CPS"],
    },
    "프로그램세포사멸리간드1": {
        "standard_gene_symbol": "CD274",
        "clinical_alias": "PD-L1",
        "alteration_types": ["overexpression"],
        "synonyms_for_search": ["PD-L1", "CD274"],
    },
    # ----------------------------------------------------------------- HER2
    "her2": {
        "standard_gene_symbol": "ERBB2",
        "clinical_alias": "HER2",
        "alteration_types": ["amplification", "overexpression", "mutation"],
        "synonyms_for_search": ["ERBB2", "HER-2", "HER2/neu", "NGL", "NEU"],
    },
    "her-2": {
        "standard_gene_symbol": "ERBB2",
        "clinical_alias": "HER2",
        "alteration_types": ["amplification", "overexpression", "mutation"],
        "synonyms_for_search": ["ERBB2", "HER2/neu"],
    },
    "erbb2": {
        "standard_gene_symbol": "ERBB2",
        "clinical_alias": "HER2",
        "alteration_types": ["amplification", "overexpression", "mutation"],
        "synonyms_for_search": ["HER2", "HER-2/neu", "NEU"],
    },
    "her2/neu": {
        "standard_gene_symbol": "ERBB2",
        "clinical_alias": "HER2",
        "alteration_types": ["amplification", "overexpression"],
        "synonyms_for_search": ["ERBB2", "HER2"],
    },
    "her2 양성": {
        "standard_gene_symbol": "ERBB2",
        "clinical_alias": "HER2",
        "alteration_types": ["overexpression", "amplification"],
        "synonyms_for_search": ["HER2 positive", "ERBB2"],
    },
    "인간표피성장인자수용체2": {
        "standard_gene_symbol": "ERBB2",
        "clinical_alias": "HER2",
        "alteration_types": ["amplification", "overexpression"],
        "synonyms_for_search": ["HER2", "ERBB2"],
    },
    # ----------------------------------------------------------------- ALK
    "alk": {
        "standard_gene_symbol": "ALK",
        "clinical_alias": "ALK",
        "alteration_types": ["fusion", "mutation", "amplification"],
        "synonyms_for_search": ["ALK", "anaplastic lymphoma kinase", "CD246"],
    },
    "alk 재배열": {
        "standard_gene_symbol": "ALK",
        "clinical_alias": "ALK fusion",
        "alteration_types": ["fusion"],
        "synonyms_for_search": ["ALK rearrangement", "ALK fusion", "EML4-ALK"],
    },
    "eml4-alk": {
        "standard_gene_symbol": "ALK",
        "clinical_alias": "ALK EML4-ALK fusion",
        "alteration_types": ["fusion"],
        "synonyms_for_search": ["EML4-ALK", "ALK fusion"],
    },
    # ---------------------------------------------------------------- KRAS
    "kras": {
        "standard_gene_symbol": "KRAS",
        "clinical_alias": "KRAS",
        "alteration_types": ["mutation", "amplification"],
        "synonyms_for_search": ["KRAS", "Ki-ras", "C-K-ras"],
    },
    "kras g12c": {
        "standard_gene_symbol": "KRAS",
        "clinical_alias": "KRAS G12C",
        "alteration_types": ["point_mutation"],
        "synonyms_for_search": ["KRAS p.G12C", "KRAS codon 12"],
    },
    "kras g12d": {
        "standard_gene_symbol": "KRAS",
        "clinical_alias": "KRAS G12D",
        "alteration_types": ["point_mutation"],
        "synonyms_for_search": ["KRAS p.G12D"],
    },
    # --------------------------------------------------------------- BRAF
    "braf": {
        "standard_gene_symbol": "BRAF",
        "clinical_alias": "BRAF",
        "alteration_types": ["mutation", "fusion"],
        "synonyms_for_search": ["BRAF", "B-Raf", "proto-oncogene B-Raf"],
    },
    "braf v600e": {
        "standard_gene_symbol": "BRAF",
        "clinical_alias": "BRAF V600E",
        "alteration_types": ["point_mutation"],
        "synonyms_for_search": ["BRAF p.V600E", "BRAF codon 600"],
    },
    # --------------------------------------------------------------- BRCA
    "brca1": {
        "standard_gene_symbol": "BRCA1",
        "clinical_alias": "BRCA1",
        "alteration_types": ["mutation", "deletion"],
        "synonyms_for_search": ["BRCA1", "breast cancer type 1 susceptibility"],
    },
    "brca2": {
        "standard_gene_symbol": "BRCA2",
        "clinical_alias": "BRCA2",
        "alteration_types": ["mutation", "deletion"],
        "synonyms_for_search": ["BRCA2", "breast cancer type 2 susceptibility"],
    },
    # --------------------------------------------------------------- MET
    "met": {
        "standard_gene_symbol": "MET",
        "clinical_alias": "MET",
        "alteration_types": ["amplification", "mutation", "exon14_skip"],
        "synonyms_for_search": ["MET", "c-Met", "hepatocyte growth factor receptor"],
    },
    "met exon14": {
        "standard_gene_symbol": "MET",
        "clinical_alias": "MET exon14 skipping",
        "alteration_types": ["exon14_skip"],
        "synonyms_for_search": ["MET exon 14 skipping", "METex14"],
    },
    # --------------------------------------------------------------- ROS1
    "ros1": {
        "standard_gene_symbol": "ROS1",
        "clinical_alias": "ROS1",
        "alteration_types": ["fusion", "mutation"],
        "synonyms_for_search": ["ROS1", "ROS proto-oncogene 1"],
    },
    # --------------------------------------------------------------- NTRK
    "ntrk1": {
        "standard_gene_symbol": "NTRK1",
        "clinical_alias": "NTRK1",
        "alteration_types": ["fusion", "mutation"],
        "synonyms_for_search": ["NTRK1", "TRKA", "neurotrophic receptor tyrosine kinase 1"],
    },
    "ntrk2": {
        "standard_gene_symbol": "NTRK2",
        "clinical_alias": "NTRK2",
        "alteration_types": ["fusion", "mutation"],
        "synonyms_for_search": ["NTRK2", "TRKB"],
    },
    "ntrk3": {
        "standard_gene_symbol": "NTRK3",
        "clinical_alias": "NTRK3",
        "alteration_types": ["fusion", "mutation"],
        "synonyms_for_search": ["NTRK3", "TRKC"],
    },
    # --------------------------------------------------------------- MSI/TMB
    "msi-h": {
        "standard_gene_symbol": "MSI",
        "clinical_alias": "MSI-H",
        "alteration_types": ["microsatellite_instability"],
        "synonyms_for_search": ["MSI-H", "microsatellite instability high", "MSI high"],
    },
    "mss": {
        "standard_gene_symbol": "MSI",
        "clinical_alias": "MSS",
        "alteration_types": ["microsatellite_instability"],
        "synonyms_for_search": ["MSS", "microsatellite stable"],
    },
    "tmb": {
        "standard_gene_symbol": "TMB",
        "clinical_alias": "TMB",
        "alteration_types": ["tumor_mutational_burden"],
        "synonyms_for_search": ["TMB", "tumor mutational burden"],
    },
    "tmb-h": {
        "standard_gene_symbol": "TMB",
        "clinical_alias": "TMB-H",
        "alteration_types": ["tumor_mutational_burden"],
        "synonyms_for_search": ["TMB-H", "TMB high"],
    },
    # --------------------------------------------------------------- PIK3CA
    "pik3ca": {
        "standard_gene_symbol": "PIK3CA",
        "clinical_alias": "PIK3CA",
        "alteration_types": ["mutation", "amplification"],
        "synonyms_for_search": ["PIK3CA", "PI3K", "phosphatidylinositol 3-kinase"],
    },
    # --------------------------------------------------------------- PTEN
    "pten": {
        "standard_gene_symbol": "PTEN",
        "clinical_alias": "PTEN",
        "alteration_types": ["deletion", "mutation"],
        "synonyms_for_search": ["PTEN", "phosphatase and tensin homolog"],
    },
    # --------------------------------------------------------------- TP53
    "tp53": {
        "standard_gene_symbol": "TP53",
        "clinical_alias": "TP53",
        "alteration_types": ["mutation", "deletion"],
        "synonyms_for_search": ["TP53", "p53", "tumor protein p53"],
    },
    "p53": {
        "standard_gene_symbol": "TP53",
        "clinical_alias": "TP53",
        "alteration_types": ["mutation", "deletion"],
        "synonyms_for_search": ["TP53", "p53"],
    },
    # --------------------------------------------------------------- RET
    "ret": {
        "standard_gene_symbol": "RET",
        "clinical_alias": "RET",
        "alteration_types": ["fusion", "mutation"],
        "synonyms_for_search": ["RET", "rearranged during transfection"],
    },
    # --------------------------------------------------------------- FGFR
    "fgfr1": {
        "standard_gene_symbol": "FGFR1",
        "clinical_alias": "FGFR1",
        "alteration_types": ["amplification", "fusion", "mutation"],
        "synonyms_for_search": ["FGFR1", "fibroblast growth factor receptor 1"],
    },
    "fgfr2": {
        "standard_gene_symbol": "FGFR2",
        "clinical_alias": "FGFR2",
        "alteration_types": ["amplification", "fusion", "mutation"],
        "synonyms_for_search": ["FGFR2", "fibroblast growth factor receptor 2"],
    },
    "fgfr3": {
        "standard_gene_symbol": "FGFR3",
        "clinical_alias": "FGFR3",
        "alteration_types": ["amplification", "fusion", "mutation"],
        "synonyms_for_search": ["FGFR3", "fibroblast growth factor receptor 3"],
    },
}


def lookup(raw_input: str) -> BiomarkerEntry | None:
    """Performs a case-insensitive alias lookup in the static KB.

    Args:
        raw_input: The raw biomarker string entered by the clinician.

    Returns:
        A KB entry dict if a match is found, otherwise None.
    """
    return BIOMARKER_KB.get(raw_input.strip().lower())


def list_all_aliases() -> List[str]:
    """Returns all registered aliases in the KB.

    Returns:
        A list of lowercased alias strings.
    """
    return list(BIOMARKER_KB.keys())
