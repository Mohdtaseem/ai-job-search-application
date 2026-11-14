"""Normalization layer for resume parsing - converts AI output to backend schema format."""
import logging
from typing import Any, Dict, List, Optional
from tools.ai.schemas import LanguageLevel

logger = logging.getLogger("services.resume_normalizer")


def normalize_language_level(level: Any) -> LanguageLevel:
    """Normalize various language level formats to LanguageLevel enum."""
    if isinstance(level, LanguageLevel):
        return level
    if isinstance(level, str):
        level_lower = level.lower().strip()
        # Map common variations
        mapping = {
            "native": LanguageLevel.NATIVE,
            "c2": LanguageLevel.C2,
            "c1": LanguageLevel.C1,
            "b2": LanguageLevel.B2,
            "b1": LanguageLevel.B1,
            "a2": LanguageLevel.A2,
            "a1": LanguageLevel.A1,
            "fluent": LanguageLevel.C1,
            "professional": LanguageLevel.C1,
            "conversational": LanguageLevel.B1,
            "basic": LanguageLevel.A2,
        }
        return mapping.get(level_lower, LanguageLevel.B2)
    return LanguageLevel.B2


def normalize_languages(languages: Any) -> Dict[str, LanguageLevel]:
    """Normalize languages to Dict[str, LanguageLevel] format."""
    result: Dict[str, LanguageLevel] = {}

    if not languages:
        return result

    if isinstance(languages, dict):
        # Already in dict format: {"English": "native", "Hindi": "C1"}
        for lang, level in languages.items():
            result[str(lang).strip()] = normalize_language_level(level)
    elif isinstance(languages, list):
        # List format: ["English", "Hindi"] or [{"language": "English", "level": "native"}]
        for item in languages:
            if isinstance(item, str):
                result[item.strip()] = LanguageLevel.B2  # Default level
            elif isinstance(item, dict):
                lang = item.get("language") or item.get("name") or item.get("lang")
                level = item.get("level") or item.get("proficiency")
                if lang:
                    result[str(lang).strip()] = normalize_language_level(level)
    return result


def normalize_education(education: Any) -> List[Dict[str, Any]]:
    """Normalize education entries to AI schema format."""
    result: List[Dict[str, Any]] = []

    if not education:
        return result

    if not isinstance(education, list):
        return result

    for entry in education:
        if not isinstance(entry, dict):
            continue

        normalized: Dict[str, Any] = {}

        # Required fields with defaults
        normalized["degree"] = str(entry.get("degree") or entry.get("title") or "").strip()
        normalized["field"] = str(entry.get("field") or entry.get("major") or entry.get("specialization") or "").strip()
        normalized["institution"] = str(entry.get("institution") or entry.get("school") or entry.get("university") or "").strip()
        normalized["location"] = str(entry.get("location") or entry.get("city") or "").strip()

        # Handle year fields - support both "year" and "start_year"/"end_year"
        start_year = entry.get("start_year") or entry.get("year_start") or entry.get("year")
        end_year = entry.get("end_year") or entry.get("year_end") or entry.get("graduation_year")

        try:
            normalized["start_year"] = int(start_year) if start_year else 2000
        except (ValueError, TypeError):
            normalized["start_year"] = 2000

        try:
            normalized["end_year"] = int(end_year) if end_year else normalized["start_year"]
        except (ValueError, TypeError):
            normalized["end_year"] = normalized["start_year"]

        # Ensure end_year >= start_year
        if normalized["end_year"] < normalized["start_year"]:
            normalized["end_year"] = normalized["start_year"]

        # Optional thesis
        thesis = entry.get("thesis") or entry.get("dissertation")
        if thesis:
            normalized["thesis"] = str(thesis).strip()

        # Only add if we have meaningful data
        if normalized["degree"] or normalized["institution"]:
            result.append(normalized)

    return result


def normalize_experience(experience: Any) -> List[Dict[str, Any]]:
    """Normalize experience entries to AI schema format."""
    result: List[Dict[str, Any]] = []

    if not experience:
        return result

    if not isinstance(experience, list):
        return result

    for entry in experience:
        if not isinstance(entry, dict):
            continue

        normalized: Dict[str, Any] = {}

        # Required fields with defaults
        normalized["title"] = str(entry.get("title") or entry.get("position") or entry.get("role") or "").strip()
        normalized["company"] = str(entry.get("company") or entry.get("employer") or entry.get("organization") or "").strip()
        normalized["location"] = str(entry.get("location") or entry.get("city") or "").strip()
        normalized["start_date"] = str(entry.get("start_date") or entry.get("start") or entry.get("from") or "").strip()
        normalized["end_date"] = str(entry.get("end_date") or entry.get("end") or entry.get("to") or "Present").strip()

        # Handle bullets/responsibilities/achievements
        bullets = entry.get("bullets") or entry.get("responsibilities") or entry.get("achievements") or entry.get("description") or []
        if isinstance(bullets, str):
            bullets = [bullets]
        elif not isinstance(bullets, list):
            bullets = []

        # Clean bullets
        normalized["bullets"] = [str(b).strip() for b in bullets if str(b).strip()]

        # If no bullets but we have description, use it
        if not normalized["bullets"] and entry.get("description"):
            desc = str(entry["description"]).strip()
            if desc:
                normalized["bullets"] = [desc]

        # Only add if we have meaningful data
        if normalized["title"] or normalized["company"]:
            result.append(normalized)

    return result


def normalize_technical_skills(skills: Any) -> Dict[str, List[str]]:
    """Normalize technical skills to Dict[str, List[str]] format."""
    result: Dict[str, List[str]] = {}

    if not skills:
        return result

    if isinstance(skills, dict):
        # Already categorized: {"Programming": ["Python", "Java"], "Cloud": ["AWS"]}
        for category, skill_list in skills.items():
            if isinstance(skill_list, list):
                result[str(category).strip()] = [str(s).strip() for s in skill_list if str(s).strip()]
            elif isinstance(skill_list, str):
                result[str(category).strip()] = [str(skill_list).strip()]
    elif isinstance(skills, list):
        # Flat list: ["Python", "Java", "AWS"] - put all under "Technical"
        flat_skills = [str(s).strip() for s in skills if str(s).strip()]
        if flat_skills:
            result["Technical"] = flat_skills

    return result


def normalize_behavioral_traits(traits: Any) -> Dict[str, str]:
    """Normalize behavioral traits to Dict[str, str] format."""
    result: Dict[str, str] = {}

    if not traits:
        return result

    if isinstance(traits, dict):
        for trait, desc in traits.items():
            result[str(trait).strip()] = str(desc).strip()
    elif isinstance(traits, list):
        for item in traits:
            if isinstance(item, dict):
                trait = item.get("trait") or item.get("name")
                desc = item.get("description") or item.get("desc")
                if trait:
                    result[str(trait).strip()] = str(desc).strip() if desc else ""
            elif isinstance(item, str):
                result[item.strip()] = ""

    return result


def normalize_target_sectors(sectors: Any) -> Dict[str, List[str]]:
    """Normalize target sectors to Dict[str, List[str]] format."""
    result: Dict[str, List[str]] = {}

    if not sectors:
        return result

    if isinstance(sectors, dict):
        for sector, companies in sectors.items():
            if isinstance(companies, list):
                result[str(sector).strip()] = [str(c).strip() for c in companies if str(c).strip()]
            elif isinstance(companies, str):
                result[str(sector).strip()] = [str(companies).strip()]
    elif isinstance(sectors, list):
        for item in sectors:
            if isinstance(item, dict):
                sector = item.get("sector") or item.get("name")
                companies = item.get("example_companies") or item.get("companies") or []
                if sector:
                    if isinstance(companies, list):
                        result[str(sector).strip()] = [str(c).strip() for c in companies if str(c).strip()]
                    elif isinstance(companies, str):
                        result[str(sector).strip()] = [str(companies).strip()]
            elif isinstance(item, str):
                result[item.strip()] = []

    return result


def normalize_list_field(value: Any, default: List = None) -> List[str]:
    """Normalize any field to List[str]."""
    if default is None:
        default = []
    if not value:
        return default
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str):
        return [value.strip()]
    return default


def normalize_ai_profile(profile_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalize AI profile output to match tools.ai.schemas.CandidateProfile format.
    Handles malformed data from Gemini JSON mode.
    """
    normalized: Dict[str, Any] = {}

    # Basic string fields - handle multiple field name variations
    normalized["name"] = str(profile_data.get("name") or "").strip()
    normalized["location"] = str(profile_data.get("location") or "").strip()
    normalized["cv_language"] = str(profile_data.get("cv_language") or profile_data.get("cvLanguage") or "English").strip()

    # Handle employment_status variations: employment_status, employmentStatus, employment_type, employmentType
    emp_status = (profile_data.get("employment_status")
                  or profile_data.get("employmentStatus")
                  or profile_data.get("employment_type")
                  or profile_data.get("employmentType")
                  or "")
    normalized["employment_status"] = str(emp_status).strip()

    # Handle linkedin_headline variations: linkedin_headline, linkedinHeadline, linkedin, linkedin_url
    linkedin = (profile_data.get("linkedin_headline")
                or profile_data.get("linkedinHeadline")
                or profile_data.get("linkedin")
                or profile_data.get("linkedin_url")
                or profile_data.get("linkedinUrl")
                or "")
    normalized["linkedin_headline"] = str(linkedin).strip()

    # Complex fields with normalization
    normalized["languages"] = normalize_languages(profile_data.get("languages"))
    normalized["education"] = normalize_education(profile_data.get("education"))
    normalized["experience"] = normalize_experience(profile_data.get("experience"))
    normalized["technical_skills"] = normalize_technical_skills(profile_data.get("technical_skills") or profile_data.get("technicalSkills") or profile_data.get("skills"))
    normalized["certifications"] = normalize_list_field(profile_data.get("certifications"))
    normalized["publications"] = normalize_list_field(profile_data.get("publications"))
    normalized["awards"] = normalize_list_field(profile_data.get("awards"))
    normalized["behavioral_traits"] = normalize_behavioral_traits(profile_data.get("behavioral_traits") or profile_data.get("behavioralTraits"))
    normalized["strengths"] = normalize_list_field(profile_data.get("strengths"))
    normalized["growth_areas"] = normalize_list_field(profile_data.get("growth_areas") or profile_data.get("growthAreas"))
    normalized["ideal_environment"] = normalize_list_field(profile_data.get("ideal_environment") or profile_data.get("idealEnvironment"))
    normalized["passions"] = normalize_list_field(profile_data.get("passions"))
    normalized["target_sectors"] = normalize_target_sectors(profile_data.get("target_sectors") or profile_data.get("targetSectors"))
    normalized["dealbreakers"] = normalize_list_field(profile_data.get("dealbreakers"))

    # Validate required fields are present (at least empty values)
    if not normalized["name"]:
        logger.warning("Normalized profile missing name")
    if not normalized["employment_status"]:
        logger.warning("Normalized profile missing employment_status")
    if not normalized["linkedin_headline"]:
        logger.warning("Normalized profile missing linkedin_headline")

    return normalized


def convert_ai_to_backend_profile(ai_profile: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convert from tools.ai.schemas.CandidateProfile format to backend.app.schemas.profile.ProfileCreate format.
    """
    backend: Dict[str, Any] = {}

    # Direct mappings
    backend["name"] = ai_profile.get("name", "")
    backend["location"] = ai_profile.get("location")
    backend["cv_language"] = "en" if ai_profile.get("cv_language", "").lower().startswith("en") else ai_profile.get("cv_language", "en")
    backend["employment_status"] = ai_profile.get("employment_status")
    backend["linkedin_headline"] = ai_profile.get("linkedin_headline")

    # languages: Dict[str, LanguageLevel] -> List[str]
    languages = ai_profile.get("languages", {})
    backend["languages"] = list(languages.keys()) if isinstance(languages, dict) else []

    # education: convert EducationEntry format
    ai_education = ai_profile.get("education", [])
    backend_education = []
    for edu in ai_education:
        if isinstance(edu, dict):
            backend_education.append({
                "degree": edu.get("degree", ""),
                "field": edu.get("field", ""),
                "institution": edu.get("institution", ""),
                "year_start": edu.get("start_year", 2000),
                "year_end": edu.get("end_year", 2000),
                "thesis": edu.get("thesis"),
                "topics": [],  # Not in AI schema
            })
    backend["education"] = backend_education

    # experience: convert ExperienceEntry format
    ai_experience = ai_profile.get("experience", [])
    backend_experience = []
    for exp in ai_experience:
        if isinstance(exp, dict):
            backend_experience.append({
                "title": exp.get("title", ""),
                "company": exp.get("company", ""),
                "location": exp.get("location", ""),
                "start_date": exp.get("start_date", ""),
                "end_date": exp.get("end_date", "Present"),
                "responsibilities": exp.get("bullets", []),
                "achievements": [],  # Not in AI schema
            })
    backend["experience"] = backend_experience

    # technical_skills: Dict[str, List[str]] -> List[str] (flatten)
    tech_skills = ai_profile.get("technical_skills", {})
    flat_skills = []
    if isinstance(tech_skills, dict):
        for skill_list in tech_skills.values():
            if isinstance(skill_list, list):
                flat_skills.extend(skill_list)
    backend["technical_skills"] = flat_skills

    # certifications
    backend["certifications"] = ai_profile.get("certifications", [])

    # publications: List[str] -> List[dict]
    pubs = ai_profile.get("publications", [])
    backend["publications"] = [{"title": p} for p in pubs] if isinstance(pubs, list) else []

    # awards
    backend["awards"] = ai_profile.get("awards", [])

    # behavioral_traits: Dict[str, str] -> List[BehavioralTrait]
    traits = ai_profile.get("behavioral_traits", {})
    backend["behavioral_traits"] = [{"trait": k, "description": v} for k, v in traits.items()] if isinstance(traits, dict) else []

    # strengths, growth_areas, ideal_environment, passions
    backend["strengths"] = ai_profile.get("strengths", [])
    backend["growth_areas"] = ai_profile.get("growth_areas", [])
    backend["ideal_environment"] = ai_profile.get("ideal_environment", [])
    backend["passions"] = ai_profile.get("passions", [])

    # target_sectors: Dict[str, List[str]] -> List[TargetSector]
    sectors = ai_profile.get("target_sectors", {})
    backend["target_sectors"] = [{"sector": k, "example_companies": v} for k, v in sectors.items()] if isinstance(sectors, dict) else []

    # dealbreakers
    backend["dealbreakers"] = ai_profile.get("dealbreakers", [])

    return backend


def parse_and_normalize_resume(raw_ai_output: Any) -> Dict[str, Any]:
    """
    Main entry point: parse raw AI output (could be dict or JSON string)
    and normalize to backend ProfileCreate format.
    """
    # Handle string input (JSON)
    if isinstance(raw_ai_output, str):
        import json
        try:
            raw_ai_output = json.loads(raw_ai_output)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse AI output as JSON: {e}")
            raise ValueError(f"Invalid JSON from AI: {e}")

    if not isinstance(raw_ai_output, dict):
        raise ValueError(f"Expected dict from AI, got {type(raw_ai_output)}")

    # Step 1: Normalize to AI schema format (handles Gemini malformed output)
    ai_normalized = normalize_ai_profile(raw_ai_output)

    # Step 2: Convert to backend schema format
    backend_profile = convert_ai_to_backend_profile(ai_normalized)

    return backend_profile