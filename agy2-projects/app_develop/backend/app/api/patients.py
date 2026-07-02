"""Patients API Router.

Manages patient registration, clinical profile updates, treatment histories, and cascading deletions.
"""

import uuid
import json
from typing import Any, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.core.security import verify_clinician_role
from app.core.logging import logger
from app.core.encryption import encrypt_data, decrypt_data
from app.schemas.patient import (
    PatientCreate, PatientResponse,
    ClinicalProfileCreate, ClinicalProfileResponse
)
from app.schemas.treatment import (
    PatientTreatmentCreate, PatientTreatmentResponse
)

router = APIRouter(prefix="/api/patients", tags=["patients"])


@router.post(
    "",
    response_model=PatientResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_clinician_role)]
)
async def create_patient(
    patient: PatientCreate,
    db: AsyncSession = Depends(get_db)
) -> Any:
    """Creates a new patient record using Plain SQL.

    Args:
        patient: Patient input data.
        db: Async database session.

    Returns:
        The newly created patient details.
    """
    patient_id = uuid.uuid4()
    query = text("""
        INSERT INTO patients (patient_id, name, email, age, sex)
        VALUES (:patient_id, :name, :email, :age, :sex)
        RETURNING patient_id, name, email, age, sex, created_at, updated_at
    """)
    try:
        result = await db.execute(
            query,
            {
                "patient_id": str(patient_id),
                "name": encrypt_data(patient.name),
                "email": encrypt_data(patient.email),
                "age": patient.age,
                "sex": patient.sex
            }
        )
        await db.commit()
        row = result.fetchone()
        if not row:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create patient record."
            )
        # Decrypt before returning to caller
        row_dict = dict(row._mapping)
        row_dict["name"] = decrypt_data(row_dict["name"])
        row_dict["email"] = decrypt_data(row_dict["email"])
        return row_dict
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Database error in create_patient: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Database error: {str(e)}"
        )


@router.get(
    "",
    response_model=List[PatientResponse],
    dependencies=[Depends(verify_clinician_role)]
)
async def list_patients(
    limit: int = 50,
    db: AsyncSession = Depends(get_db)
) -> Any:
    """Retrieves list of patients.
    """
    query = text("""
        SELECT patient_id, name, email, age, sex, created_at, updated_at
        FROM patients
        ORDER BY created_at DESC
        LIMIT :limit
    """)
    try:
        result = await db.execute(query, {"limit": limit})
        rows = result.fetchall()
        # Decrypt encrypted fields for each patient
        decrypted = []
        for row in rows:
            row_dict = dict(row._mapping)
            try:
                row_dict["name"] = decrypt_data(row_dict["name"])
                row_dict["email"] = decrypt_data(row_dict["email"])
            except Exception:
                pass  # Leave as-is if not encrypted (migration scenario)
            decrypted.append(row_dict)
        return decrypted
    except Exception as e:
        logger.error(f"Database error in list_patients: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Database error: {str(e)}"
        )


@router.get(
    "/{patient_id}",
    response_model=PatientResponse,
    dependencies=[Depends(verify_clinician_role)]
)
async def get_patient(
    patient_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
) -> Any:
    """Retrieves a specific patient record by ID.

    Args:
        patient_id: The UUID of the patient.
        db: Async database session.

    Returns:
        The matching patient record.
    """
    query = text("""
        SELECT patient_id, name, email, age, sex, created_at, updated_at
        FROM patients
        WHERE patient_id = :patient_id
    """)
    try:
        result = await db.execute(query, {"patient_id": str(patient_id)})
        row = result.fetchone()
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Patient not found."
            )
        row_dict = dict(row._mapping)
        try:
            row_dict["name"] = decrypt_data(row_dict["name"])
            row_dict["email"] = decrypt_data(row_dict["email"])
        except Exception:
            pass  # Leave as-is if not encrypted (migration scenario)
        return row_dict
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Database error in get_patient: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Database error: {str(e)}"
        )


@router.delete(
    "/{patient_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_clinician_role)]
)
async def delete_patient(
    patient_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
) -> None:
    """Deletes a patient and all their associated profiles, biomarkers, and treatments."""
    check_query = text("SELECT 1 FROM patients WHERE patient_id = :patient_id")
    check_result = await db.execute(check_query, {"patient_id": str(patient_id)})
    if not check_result.fetchone():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found."
        )

    try:
        # Delete dependent rows to avoid SQLite foreign key constraints issues (manually cascade)
        # 1. treatment_drugs
        await db.execute(
            text("""
                DELETE FROM treatment_drugs 
                WHERE current_treatment_id IN (
                    SELECT current_treatment_id FROM current_treatments WHERE patient_id = :patient_id
                )
            """),
            {"patient_id": str(patient_id)}
        )
        # 2. current_treatments
        await db.execute(
            text("DELETE FROM current_treatments WHERE patient_id = :patient_id"),
            {"patient_id": str(patient_id)}
        )
        # 3. prior_treatments
        await db.execute(
            text("""
                DELETE FROM prior_treatments 
                WHERE profile_id IN (
                    SELECT profile_id FROM clinical_profiles WHERE patient_id = :patient_id
                )
            """),
            {"patient_id": str(patient_id)}
        )
        # 4. biomarkers
        await db.execute(
            text("""
                DELETE FROM biomarkers 
                WHERE profile_id IN (
                    SELECT profile_id FROM clinical_profiles WHERE patient_id = :patient_id
                )
            """),
            {"patient_id": str(patient_id)}
        )
        # 5. clinical_profiles
        await db.execute(
            text("DELETE FROM clinical_profiles WHERE patient_id = :patient_id"),
            {"patient_id": str(patient_id)}
        )
        # 6. patients
        await db.execute(
            text("DELETE FROM patients WHERE patient_id = :patient_id"),
            {"patient_id": str(patient_id)}
        )
        await db.commit()
    except Exception as e:
        await db.rollback()
        logger.error(f"Database error in delete_patient: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Database error: {str(e)}"
        )


@router.post(
    "/{patient_id}/clinical-profile",
    response_model=ClinicalProfileResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_clinician_role)]
)
async def create_clinical_profile(
    patient_id: uuid.UUID,
    profile: ClinicalProfileCreate,
    db: AsyncSession = Depends(get_db)
) -> Any:
    """Registers a clinical profile and associated biomarkers for a patient using Plain SQL.

    Args:
        patient_id: The UUID of the patient.
        profile: Clinical profile and biomarkers data.
        db: Async database session.

    Returns:
        The registered clinical profile including biomarker details.
    """
    # 1. Verify patient existence
    check_query = text("SELECT 1 FROM patients WHERE patient_id = :patient_id")
    check_result = await db.execute(check_query, {"patient_id": str(patient_id)})
    if not check_result.fetchone():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found."
        )

    try:
        # 2. Insert clinical profile
        profile_id = uuid.uuid4()
        profile_query = text("""
            INSERT INTO clinical_profiles (profile_id, patient_id, cancer_type, stage, treatment_intent)
            VALUES (:profile_id, :patient_id, :cancer_type, :stage, :treatment_intent)
            RETURNING profile_id, patient_id, cancer_type, stage, treatment_intent, created_at
        """)
        profile_result = await db.execute(
            profile_query,
            {
                "profile_id": str(profile_id),
                "patient_id": str(patient_id),
                "cancer_type": profile.cancer_type,
                "stage": profile.stage,
                "treatment_intent": profile.treatment_intent
            }
        )
        profile_row = profile_result.fetchone()
        if not profile_row:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create clinical profile."
            )

        inserted_biomarkers = []

        # 3. Insert biomarkers if provided
        for bm in profile.biomarkers:
            biomarker_id = uuid.uuid4()
            synonyms_json = json.dumps(bm.synonyms_for_search) if bm.synonyms_for_search is not None else None
            bm_query = text("""
                INSERT INTO biomarkers (
                    biomarker_id, profile_id, raw_input, standard_gene_symbol, clinical_alias,
                    alteration_type, standard_variant, synonyms_for_search,
                    confidence, requires_clinician_review, review_reason
                ) VALUES (
                    :biomarker_id, :profile_id, :raw_input, :standard_gene_symbol, :clinical_alias,
                    :alteration_type, :standard_variant, :synonyms_for_search,
                    :confidence, :requires_clinician_review, :review_reason
                ) RETURNING biomarker_id, profile_id, raw_input, standard_gene_symbol, clinical_alias,
                          alteration_type, standard_variant, synonyms_for_search, confidence,
                          requires_clinician_review, review_reason
            """)
            bm_result = await db.execute(
                bm_query,
                {
                    "biomarker_id": str(biomarker_id),
                    "profile_id": str(profile_id),
                    "raw_input": bm.raw_input,
                    "standard_gene_symbol": bm.standard_gene_symbol,
                    "clinical_alias": bm.clinical_alias,
                    "alteration_type": bm.alteration_type,
                    "standard_variant": bm.standard_variant,
                    "synonyms_for_search": synonyms_json,
                    "confidence": bm.confidence,
                    "requires_clinician_review": bm.requires_clinician_review,
                    "review_reason": bm.review_reason
                }
            )
            bm_row = bm_result.fetchone()
            if bm_row:
                # Convert raw synonyms_for_search back to list/dict for response schema validation
                bm_dict = dict(bm_row._mapping)
                if isinstance(bm_dict.get("synonyms_for_search"), str):
                    try:
                        bm_dict["synonyms_for_search"] = json.loads(bm_dict["synonyms_for_search"])
                    except Exception:
                        bm_dict["synonyms_for_search"] = []
                elif bm_dict.get("synonyms_for_search") is None:
                    bm_dict["synonyms_for_search"] = []
                inserted_biomarkers.append(bm_dict)

        await db.commit()

        # Construct response structure
        return {
            "profile_id": profile_row.profile_id,
            "patient_id": profile_row.patient_id,
            "cancer_type": profile_row.cancer_type,
            "stage": profile_row.stage,
            "treatment_intent": profile_row.treatment_intent,
            "created_at": profile_row.created_at,
            "biomarkers": inserted_biomarkers
        }

    except Exception as e:
        await db.rollback()
        logger.error(f"Database error in create_clinical_profile: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Database error during profile setup: {str(e)}"
        )


@router.post(
    "/{patient_id}/treatments",
    response_model=PatientTreatmentResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_clinician_role)]
)
async def register_treatments(
    patient_id: uuid.UUID,
    treatments: PatientTreatmentCreate,
    db: AsyncSession = Depends(get_db)
) -> Any:
    """Registers prior and current treatments for a patient in a single transaction.

    Args:
        patient_id: The UUID of the patient.
        treatments: Prior and current treatment details.
        db: Async database session.

    Returns:
        The inserted treatment history summaries.
    """
    # 1. Verify patient existence
    check_query = text("SELECT 1 FROM patients WHERE patient_id = :patient_id")
    check_result = await db.execute(check_query, {"patient_id": str(patient_id)})
    if not check_result.fetchone():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found."
        )

    try:
        # Get patient's latest clinical profile (required for prior treatments mapping)
        profile_query = text("""
            SELECT profile_id FROM clinical_profiles
            WHERE patient_id = :patient_id
            ORDER BY created_at DESC LIMIT 1
        """)
        profile_result = await db.execute(profile_query, {"patient_id": str(patient_id)})
        profile_row = profile_result.fetchone()

        inserted_priors = []
        # Register Prior Treatments if profile exists
        if treatments.prior_treatments:
            if not profile_row:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Clinical profile must be registered before adding prior treatments."
                )

            profile_id = profile_row.profile_id
            for pt in treatments.prior_treatments:
                treatment_id = uuid.uuid4()
                pt_query = text("""
                    INSERT INTO prior_treatments (treatment_id, profile_id, drug_name, generic_name)
                    VALUES (:treatment_id, :profile_id, :drug_name, :generic_name)
                    RETURNING treatment_id, profile_id, drug_name, generic_name
                """)
                pt_result = await db.execute(
                    pt_query,
                    {
                        "treatment_id": str(treatment_id),
                        "profile_id": str(profile_id),
                        "drug_name": pt.drug_name,
                        "generic_name": pt.generic_name
                    }
                )
                pt_row = pt_result.fetchone()
                if pt_row:
                    inserted_priors.append(pt_row)

        inserted_currents = []
        # Register Current Treatments and associated drugs
        for ct in treatments.current_treatments:
            current_treatment_id = uuid.uuid4()
            ct_query = text("""
                INSERT INTO current_treatments (current_treatment_id, patient_id, regimen_name, treatment_line, start_date)
                VALUES (:current_treatment_id, :patient_id, :regimen_name, :treatment_line, :start_date)
                RETURNING current_treatment_id, patient_id, regimen_name, treatment_line, start_date, created_at
            """)
            ct_result = await db.execute(
                ct_query,
                {
                    "current_treatment_id": str(current_treatment_id),
                    "patient_id": str(patient_id),
                    "regimen_name": ct.regimen_name,
                    "treatment_line": ct.treatment_line,
                    "start_date": ct.start_date
                }
            )
            ct_row = ct_result.fetchone()
            if not ct_row:
                continue

            current_id = ct_row.current_treatment_id
            inserted_drugs = []

            for drug in ct.drugs:
                drug_id = uuid.uuid4()
                drug_query = text("""
                    INSERT INTO treatment_drugs (
                        drug_id, current_treatment_id, input_name, generic_name, brand_name, route, cycle
                    ) VALUES (
                        :drug_id, :current_treatment_id, :input_name, :generic_name, :brand_name, :route, :cycle
                    ) RETURNING drug_id, current_treatment_id, input_name, generic_name, brand_name, route, cycle
                """)
                drug_result = await db.execute(
                    drug_query,
                    {
                        "drug_id": str(drug_id),
                        "current_treatment_id": str(current_id),
                        "input_name": drug.input_name,
                        "generic_name": drug.generic_name,
                        "brand_name": drug.brand_name,
                        "route": drug.route,
                        "cycle": drug.cycle
                    }
                )
                drug_row = drug_result.fetchone()
                if drug_row:
                    inserted_drugs.append(drug_row)

            # Build current treatment regimen structure
            inserted_currents.append({
                "current_treatment_id": ct_row.current_treatment_id,
                "patient_id": ct_row.patient_id,
                "regimen_name": ct_row.regimen_name,
                "treatment_line": ct_row.treatment_line,
                "start_date": ct_row.start_date,
                "created_at": ct_row.created_at,
                "drugs": inserted_drugs
            })

        await db.commit()
        return {
            "patient_id": patient_id,
            "prior_treatments": inserted_priors,
            "current_treatments": inserted_currents
        }

    except Exception as e:
        await db.rollback()
        logger.error(f"Database error in register_treatments: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Database error during treatments registration: {str(e)}"
        )


@router.get(
    "/{patient_id}/treatments",
    response_model=PatientTreatmentResponse,
    dependencies=[Depends(verify_clinician_role)]
)
async def get_patient_treatments(
    patient_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
) -> Any:
    """Retrieves all registered prior and current treatments for a patient.

    Args:
        patient_id: The UUID of the patient.
        db: Async database session.

    Returns:
        The matched patient treatment history.
    """
    # 1. Verify patient existence
    check_query = text("SELECT 1 FROM patients WHERE patient_id = :patient_id")
    check_result = await db.execute(check_query, {"patient_id": str(patient_id)})
    if not check_result.fetchone():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found."
        )

    try:
        # 2. Fetch prior treatments
        prior_query = text("""
            SELECT pt.treatment_id, pt.profile_id, pt.drug_name, pt.generic_name
            FROM prior_treatments pt
            JOIN clinical_profiles cp ON pt.profile_id = cp.profile_id
            WHERE cp.patient_id = :patient_id
        """)
        priors_result = await db.execute(prior_query, {"patient_id": str(patient_id)})
        priors = priors_result.fetchall()

        # 3. Fetch current treatments
        current_query = text("""
            SELECT current_treatment_id, patient_id, regimen_name, treatment_line, start_date, created_at
            FROM current_treatments
            WHERE patient_id = :patient_id
        """)
        currents_result = await db.execute(current_query, {"patient_id": str(patient_id)})
        currents = currents_result.fetchall()

        structured_currents = []
        # 4. Fetch drugs for each current treatment
        for ct in currents:
            drug_query = text("""
                SELECT drug_id, current_treatment_id, input_name, generic_name, brand_name, route, cycle
                FROM treatment_drugs
                WHERE current_treatment_id = :current_treatment_id
            """)
            drugs_result = await db.execute(drug_query, {"current_treatment_id": str(ct.current_treatment_id)})
            drugs = drugs_result.fetchall()

            structured_currents.append({
                "current_treatment_id": ct.current_treatment_id,
                "patient_id": ct.patient_id,
                "regimen_name": ct.regimen_name,
                "treatment_line": ct.treatment_line,
                "start_date": ct.start_date,
                "created_at": ct.created_at,
                "drugs": drugs
            })

        return {
            "patient_id": patient_id,
            "prior_treatments": priors,
            "current_treatments": structured_currents
        }
    except Exception as e:
        logger.error(f"Database error in get_patient_treatments: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Database error: {str(e)}"
        )
