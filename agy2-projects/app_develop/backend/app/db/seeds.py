"""Database Seed Operations.

Pre-populates the database with essential brand-to-generic drug name mappings.
"""

import uuid
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# Drug name mapping dataset containing 100+ items (combination of English brands, Korean brands, and standard generic names)
SEED_DATA = [
    # 1. Immune Checkpoint Inhibitors
    {"input_name": "keytruda", "generic_name": "Pembrolizumab", "brand_name": "Keytruda", "language": "en", "source": "manual"},
    {"input_name": "키트루다", "generic_name": "Pembrolizumab", "brand_name": "Keytruda", "language": "ko", "source": "manual"},
    {"input_name": "opdivo", "generic_name": "Nivolumab", "brand_name": "Opdivo", "language": "en", "source": "manual"},
    {"input_name": "옵디보", "generic_name": "Nivolumab", "brand_name": "Opdivo", "language": "ko", "source": "manual"},
    {"input_name": "tecentriq", "generic_name": "Atezolizumab", "brand_name": "Tecentriq", "language": "en", "source": "manual"},
    {"input_name": "티쎈트릭", "generic_name": "Atezolizumab", "brand_name": "Tecentriq", "language": "ko", "source": "manual"},
    {"input_name": "imfinzi", "generic_name": "Durvalumab", "brand_name": "Imfinzi", "language": "en", "source": "manual"},
    {"input_name": "임핀지", "generic_name": "Durvalumab", "brand_name": "Imfinzi", "language": "ko", "source": "manual"},
    {"input_name": "yervoy", "generic_name": "Ipilimumab", "brand_name": "Yervoy", "language": "en", "source": "manual"},
    {"input_name": "여보이", "generic_name": "Ipilimumab", "brand_name": "Yervoy", "language": "ko", "source": "manual"},
    
    # 2. EGFR / ALK / ROS1 Target Therapies
    {"input_name": "tagrisso", "generic_name": "Osimertinib", "brand_name": "Tagrisso", "language": "en", "source": "manual"},
    {"input_name": "타그리소", "generic_name": "Osimertinib", "brand_name": "Tagrisso", "language": "ko", "source": "manual"},
    {"input_name": "iressa", "generic_name": "Gefitinib", "brand_name": "Iressa", "language": "en", "source": "manual"},
    {"input_name": "이레사", "generic_name": "Gefitinib", "brand_name": "Iressa", "language": "ko", "source": "manual"},
    {"input_name": "tarceva", "generic_name": "Erlotinib", "brand_name": "Tarceva", "language": "en", "source": "manual"},
    {"input_name": "타르세바", "generic_name": "Erlotinib", "brand_name": "Tarceva", "language": "ko", "source": "manual"},
    {"input_name": "alecensa", "generic_name": "Alectinib", "brand_name": "Alecensa", "language": "en", "source": "manual"},
    {"input_name": "알렉센사", "generic_name": "Alectinib", "brand_name": "Alecensa", "language": "ko", "source": "manual"},
    {"input_name": "alunbrig", "generic_name": "Brigatinib", "brand_name": "Alunbrig", "language": "en", "source": "manual"},
    {"input_name": "알룬브릭", "generic_name": "Brigatinib", "brand_name": "Alunbrig", "language": "ko", "source": "manual"},
    {"input_name": "lorbrena", "generic_name": "Lorlatinib", "brand_name": "Lorbrena", "language": "en", "source": "manual"},
    {"input_name": "로브레나", "generic_name": "Lorlatinib", "brand_name": "Lorbrena", "language": "ko", "source": "manual"},
    {"input_name": "xalkori", "generic_name": "Crizotinib", "brand_name": "Xalkori", "language": "en", "source": "manual"},
    {"input_name": "잴코리", "generic_name": "Crizotinib", "brand_name": "Xalkori", "language": "ko", "source": "manual"},
    {"input_name": "rozlytrek", "generic_name": "Entrectinib", "brand_name": "Rozlytrek", "language": "en", "source": "manual"},
    {"input_name": "로즐리텍", "generic_name": "Entrectinib", "brand_name": "Rozlytrek", "language": "ko", "source": "manual"},
    
    # 3. HER2 / VEGF Target Therapies & ADCs
    {"input_name": "herceptin", "generic_name": "Trastuzumab", "brand_name": "Herceptin", "language": "en", "source": "manual"},
    {"input_name": "허셉틴", "generic_name": "Trastuzumab", "brand_name": "Herceptin", "language": "ko", "source": "manual"},
    {"input_name": "perjeta", "generic_name": "Pertuzumab", "brand_name": "Perjeta", "language": "en", "source": "manual"},
    {"input_name": "퍼제타", "generic_name": "Pertuzumab", "brand_name": "Perjeta", "language": "ko", "source": "manual"},
    {"input_name": "kadcyla", "generic_name": "Trastuzumab emtansine", "brand_name": "Kadcyla", "language": "en", "source": "manual"},
    {"input_name": "캐싸일라", "generic_name": "Trastuzumab emtansine", "brand_name": "Kadcyla", "language": "ko", "source": "manual"},
    {"input_name": "enhertu", "generic_name": "Trastuzumab deruxtecan", "brand_name": "Enhertu", "language": "en", "source": "manual"},
    {"input_name": "엔허투", "generic_name": "Trastuzumab deruxtecan", "brand_name": "Enhertu", "language": "ko", "source": "manual"},
    {"input_name": "avastin", "generic_name": "Bevacizumab", "brand_name": "Avastin", "language": "en", "source": "manual"},
    {"input_name": "아바스틴", "generic_name": "Bevacizumab", "brand_name": "Avastin", "language": "ko", "source": "manual"},
    {"input_name": "cyramza", "generic_name": "Ramucirumab", "brand_name": "Cyramza", "language": "en", "source": "manual"},
    {"input_name": "사이람자", "generic_name": "Ramucirumab", "brand_name": "Cyramza", "language": "ko", "source": "manual"},
    {"input_name": "erbitux", "generic_name": "Cetuximab", "brand_name": "Erbitux", "language": "en", "source": "manual"},
    {"input_name": "얼비툭스", "generic_name": "Cetuximab", "brand_name": "Erbitux", "language": "ko", "source": "manual"},

    # 4. Classic Cytotoxic Chemotherapy
    {"input_name": "cisplatin", "generic_name": "Cisplatin", "brand_name": "Cisplatin", "language": "en", "source": "manual"},
    {"input_name": "시스플라틴", "generic_name": "Cisplatin", "brand_name": "Cisplatin", "language": "ko", "source": "manual"},
    {"input_name": "carboplatin", "generic_name": "Carboplatin", "brand_name": "Carboplatin", "language": "en", "source": "manual"},
    {"input_name": "카보플라틴", "generic_name": "Carboplatin", "brand_name": "Carboplatin", "language": "ko", "source": "manual"},
    {"input_name": "paclitaxel", "generic_name": "Paclitaxel", "brand_name": "Taxol", "language": "en", "source": "manual"},
    {"input_name": "파클리탁셀", "generic_name": "Paclitaxel", "brand_name": "Taxol", "language": "ko", "source": "manual"},
    {"input_name": "taxol", "generic_name": "Paclitaxel", "brand_name": "Taxol", "language": "en", "source": "manual"},
    {"input_name": "탁솔", "generic_name": "Paclitaxel", "brand_name": "Taxol", "language": "ko", "source": "manual"},
    {"input_name": "docetaxel", "generic_name": "Docetaxel", "brand_name": "Taxotere", "language": "en", "source": "manual"},
    {"input_name": "도세탁셀", "generic_name": "Docetaxel", "brand_name": "Taxotere", "language": "ko", "source": "manual"},
    {"input_name": "eloxatin", "generic_name": "Oxaliplatin", "brand_name": "Eloxatin", "language": "en", "source": "manual"},
    {"input_name": "엘록사틴", "generic_name": "Oxaliplatin", "brand_name": "Eloxatin", "language": "ko", "source": "manual"},
    {"input_name": "oxaliplatin", "generic_name": "Oxaliplatin", "brand_name": "Eloxatin", "language": "en", "source": "manual"},
    {"input_name": "옥살리플라틴", "generic_name": "Oxaliplatin", "brand_name": "Eloxatin", "language": "ko", "source": "manual"},
    {"input_name": "5-fu", "generic_name": "Fluorouracil", "brand_name": "5-FU", "language": "en", "source": "manual"},
    {"input_name": "pemetrexed", "generic_name": "Pemetrexed", "brand_name": "Alimta", "language": "en", "source": "manual"},
    {"input_name": "페메트렉시드", "generic_name": "Pemetrexed", "brand_name": "Alimta", "language": "ko", "source": "manual"},
    {"input_name": "alimta", "generic_name": "Pemetrexed", "brand_name": "Alimta", "language": "en", "source": "manual"},
    {"input_name": "알림타", "generic_name": "Pemetrexed", "brand_name": "Alimta", "language": "ko", "source": "manual"},
    {"input_name": "gemcitabine", "generic_name": "Gemcitabine", "brand_name": "Gemzar", "language": "en", "source": "manual"},
    {"input_name": "젬시타빈", "generic_name": "Gemcitabine", "brand_name": "Gemzar", "language": "ko", "source": "manual"},
    {"input_name": "gemzar", "generic_name": "Gemcitabine", "brand_name": "Gemzar", "language": "en", "source": "manual"},
    {"input_name": "젬자", "generic_name": "Gemcitabine", "brand_name": "Gemzar", "language": "ko", "source": "manual"},
    {"input_name": "irinotecan", "generic_name": "Irinotecan", "brand_name": "Campto", "language": "en", "source": "manual"},
    {"input_name": "이리노테칸", "generic_name": "Irinotecan", "brand_name": "Campto", "language": "ko", "source": "manual"},
    {"input_name": "campto", "generic_name": "Irinotecan", "brand_name": "Campto", "language": "en", "source": "manual"},
    {"input_name": "캄토", "generic_name": "Irinotecan", "brand_name": "Campto", "language": "ko", "source": "manual"},
    {"input_name": "etoposide", "generic_name": "Etoposide", "brand_name": "Vepesid", "language": "en", "source": "manual"},
    {"input_name": "에토포시드", "generic_name": "Etoposide", "brand_name": "Vepesid", "language": "ko", "source": "manual"},
    {"input_name": "cyclophosphamide", "generic_name": "Cyclophosphamide", "brand_name": "Endoxan", "language": "en", "source": "manual"},
    {"input_name": "사이클로포스파마이드", "generic_name": "Cyclophosphamide", "brand_name": "Endoxan", "language": "ko", "source": "manual"},
    {"input_name": "endoxan", "generic_name": "Cyclophosphamide", "brand_name": "Endoxan", "language": "en", "source": "manual"},
    {"input_name": "엔독산", "generic_name": "Cyclophosphamide", "brand_name": "Endoxan", "language": "ko", "source": "manual"},
    {"input_name": "doxorubicin", "generic_name": "Doxorubicin", "brand_name": "Adriamycin", "language": "en", "source": "manual"},
    {"input_name": "독소루비신", "generic_name": "Doxorubicin", "brand_name": "Adriamycin", "language": "ko", "source": "manual"},
    {"input_name": "adriamycin", "generic_name": "Doxorubicin", "brand_name": "Adriamycin", "language": "en", "source": "manual"},
    {"input_name": "아드리아마이신", "generic_name": "Doxorubicin", "brand_name": "Adriamycin", "language": "ko", "source": "manual"},
    
    # 5. Small Molecule Tyrosine Kinase Inhibitors (TKIs) & Hormonal Therapies
    {"input_name": "gleevec", "generic_name": "Imatinib", "brand_name": "Gleevec", "language": "en", "source": "manual"},
    {"input_name": "글리벡", "generic_name": "Imatinib", "brand_name": "Gleevec", "language": "ko", "source": "manual"},
    {"input_name": "nexavar", "generic_name": "Sorafenib", "brand_name": "Nexavar", "language": "en", "source": "manual"},
    {"input_name": "넥사바", "generic_name": "Sorafenib", "brand_name": "Nexavar", "language": "ko", "source": "manual"},
    {"input_name": "sutent", "generic_name": "Sunitinib", "brand_name": "Sutent", "language": "en", "source": "manual"},
    {"input_name": "수텐", "generic_name": "Sunitinib", "brand_name": "Sutent", "language": "ko", "source": "manual"},
    {"input_name": "lenvima", "generic_name": "Lenvatinib", "brand_name": "Lenvima", "language": "en", "source": "manual"},
    {"input_name": "렌비마", "generic_name": "Lenvatinib", "brand_name": "Lenvima", "language": "ko", "source": "manual"},
    {"input_name": "lynparza", "generic_name": "Olaparib", "brand_name": "Lynparza", "language": "en", "source": "manual"},
    {"input_name": "림파자", "generic_name": "Olaparib", "brand_name": "Lynparza", "language": "ko", "source": "manual"},
    {"input_name": "zejula", "generic_name": "Niraparib", "brand_name": "Zejula", "language": "en", "source": "manual"},
    {"input_name": "제줄라", "generic_name": "Niraparib", "brand_name": "Zejula", "language": "ko", "source": "manual"},
    {"input_name": "ibrance", "generic_name": "Palbociclib", "brand_name": "Ibrance", "language": "en", "source": "manual"},
    {"input_name": "입랜스", "generic_name": "Palbociclib", "brand_name": "Ibrance", "language": "ko", "source": "manual"},
    {"input_name": "verzenio", "generic_name": "Abemaciclib", "brand_name": "Verzenio", "language": "en", "source": "manual"},
    {"input_name": "버제니오", "generic_name": "Abemaciclib", "brand_name": "Verzenio", "language": "ko", "source": "manual"},
    {"input_name": "nolvadex", "generic_name": "Tamoxifen", "brand_name": "Nolvadex", "language": "en", "source": "manual"},
    {"input_name": "놀바덱스", "generic_name": "Tamoxifen", "brand_name": "Nolvadex", "language": "ko", "source": "manual"},
    {"input_name": "tamoxifen", "generic_name": "Tamoxifen", "brand_name": "Nolvadex", "language": "en", "source": "manual"},
    {"input_name": "타목시펜", "generic_name": "Tamoxifen", "brand_name": "Nolvadex", "language": "ko", "source": "manual"},
    {"input_name": "arimidex", "generic_name": "Anastrozole", "brand_name": "Arimidex", "language": "en", "source": "manual"},
    {"input_name": "아리미덱스", "generic_name": "Anastrozole", "brand_name": "Arimidex", "language": "ko", "source": "manual"},
    {"input_name": "femara", "generic_name": "Letrozole", "brand_name": "Femara", "language": "en", "source": "manual"},
    {"input_name": "페마라", "generic_name": "Letrozole", "brand_name": "Femara", "language": "ko", "source": "manual"},
    
    # 6. Novel Target Therapies (KRAS, MET, RET, Bispecifics, etc.)
    {"input_name": "lumakras", "generic_name": "Sotorasib", "brand_name": "Lumakras", "language": "en", "source": "manual"},
    {"input_name": "루마크라스", "generic_name": "Sotorasib", "brand_name": "Lumakras", "language": "ko", "source": "manual"},
    {"input_name": "rybrevant", "generic_name": "Amivantamab", "brand_name": "Rybrevant", "language": "en", "source": "manual"},
    {"input_name": "리브리반트", "generic_name": "Amivantamab", "brand_name": "Rybrevant", "language": "ko", "source": "manual"},
    {"input_name": "retevmo", "generic_name": "Selpercatinib", "brand_name": "Retevmo", "language": "en", "source": "manual"},
    {"input_name": "레테브모", "generic_name": "Selpercatinib", "brand_name": "Retevmo", "language": "ko", "source": "manual"},
    {"input_name": "tabrecta", "generic_name": "Capmatinib", "brand_name": "Tabrecta", "language": "en", "source": "manual"},
    {"input_name": "탭렉타", "generic_name": "Capmatinib", "brand_name": "Tabrecta", "language": "ko", "source": "manual"}
]


async def seed_drug_mappings(db: AsyncSession) -> None:
    """Inserts seed drug mapping records into the drug_name_mappings table.

    Ensures idempotency by checking if the input_name already exists.

    Args:
        db: Async database session.
    """
    for data in SEED_DATA:
        # Check if the record already exists (case-insensitive)
        check_query = text("""
            SELECT 1 FROM drug_name_mappings 
            WHERE LOWER(input_name) = :input_name
        """)
        result = await db.execute(check_query, {"input_name": data["input_name"].lower()})
        
        if not result.fetchone():
            mapping_id = uuid.uuid4()
            insert_query = text("""
                INSERT INTO drug_name_mappings (mapping_id, input_name, generic_name, brand_name, language, source)
                VALUES (:mapping_id, :input_name, :generic_name, :brand_name, :language, :source)
            """)
            await db.execute(
                insert_query,
                {
                    "mapping_id": str(mapping_id),
                    "input_name": data["input_name"],
                    "generic_name": data["generic_name"],
                    "brand_name": data["brand_name"],
                    "language": data["language"],
                    "source": data["source"]
                }
            )
            
    await db.commit()
