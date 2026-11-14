"""LaTeX rendering for CV and Cover Letter generation.

This module provides functions to render LaTeX templates for CVs and cover letters
based on AI-generated content and user profile data.
"""

from typing import Dict, Any, Optional
from app.models.job import Job
from app.models.profile import CandidateProfile


def render_latex_cv(cv_content: Dict[str, Any], job: Job, profile: CandidateProfile) -> str:
    """Render a tailored CV as LaTeX using the moderncv banking style.

    Args:
        cv_content: Dict with profile_statement, experience_bullets, skills_highlight, projects_highlight
        job: Job model with title, company, etc.
        profile: CandidateProfile with user's full profile data

    Returns:
        LaTeX source code as string
    """
    # Escape LaTeX special characters
    def escape_latex(text: str) -> str:
        if not text:
            return ""
        return (text
            .replace("\\", "\\textbackslash{}")
            .replace("{", "\\{")
            .replace("}", "\\}")
            .replace("$", "\\$")
            .replace("&", "\\&")
            .replace("%", "\\%")
            .replace("#", "\\#")
            .replace("_", "\\_")
            .replace("^", "\\textasciicircum{}")
            .replace("~", "\\textasciitilde{}")
            .replace("|", "\\textbar{}")
            .replace("<", "\\textless{}")
            .replace(">", "\\textgreater{}")
        )

    # Build name
    name_parts = profile.name.split(" ", 1) if profile.name else ["", ""]
    first_name = escape_latex(name_parts[0])
    last_name = escape_latex(name_parts[1]) if len(name_parts) > 1 else ""

    # Build contact info
    location = escape_latex(profile.location or "")
    phone = ""  # Not in profile model
    email = ""  # Not in profile model, would need from user
    linkedin = escape_latex(profile.linkedin_headline or "")

    # Build profile statement
    profile_statement = escape_latex(cv_content.get("profile_statement", ""))

    # Build skills section
    technical_skills = profile.technical_skills or []
    skills_highlight = cv_content.get("skills_highlight", [])
    all_skills = list(set(technical_skills + skills_highlight))

    # Group skills by category (simple heuristic)
    skill_categories = {}
    for skill in all_skills:
        skill_lower = skill.lower()
        if any(kw in skill_lower for kw in ["python", "java", "javascript", "typescript", "go", "rust", "c++", "c#", "sql", "nosql"]):
            cat = "Programming Languages"
        elif any(kw in skill_lower for kw in ["react", "vue", "angular", "django", "flask", "fastapi", "spring", "express", "node"]):
            cat = "Frameworks & Libraries"
        elif any(kw in skill_lower for kw in ["aws", "azure", "gcp", "docker", "kubernetes", "terraform", "ci/cd", "github", "gitlab"]):
            cat = "Cloud & DevOps"
        elif any(kw in skill_lower for kw in ["ml", "ai", "machine learning", "deep learning", "nlp", "pytorch", "tensorflow", "sklearn"]):
            cat = "Machine Learning & AI"
        elif any(kw in skill_lower for kw in ["data", "pandas", "numpy", "spark", "hadoop", "kafka", "airflow", "etl"]):
            cat = "Data Engineering"
        else:
            cat = "Tools & Technologies"
        if cat not in skill_categories:
            skill_categories[cat] = []
        skill_categories[cat].append(skill)

    # Build experience section
    experience_latex = ""
    experience_bullets = cv_content.get("experience_bullets", {})
    for exp in profile.experience or []:
        title = escape_latex(exp.get("title", ""))
        company = escape_latex(exp.get("company", ""))
        location_exp = escape_latex(exp.get("location", ""))
        start_date = escape_latex(exp.get("start_date", ""))
        end_date = escape_latex(exp.get("end_date", ""))

        date_range = f"{start_date}--{end_date}" if start_date and end_date else (start_date or "")

        # Get tailored bullets for this job
        tailored_bullets = experience_bullets.get(exp.get("title", ""), [])
        if not tailored_bullets:
            tailored_bullets = exp.get("responsibilities", []) + exp.get("achievements", [])

        bullets_latex = ""
        if tailored_bullets:
            bullets_latex = "\n\\vspace{1pt}\n\\begin{itemize}\n"
            for bullet in tailored_bullets[:5]:  # Limit to 5 bullets
                bullets_latex += f"    \\item {escape_latex(bullet)}\n"
            bullets_latex += "\\end{itemize}"

        # Build cventry arguments for experience (6 args)
        cventry_args = [
            date_range,
            title,
            company,
            location_exp,
            "",  # empty arg
            bullets_latex,
        ]
        cventry_str = r"\cventry{" + "}{".join(cventry_args) + "}"
        experience_latex += r"\item{" + cventry_str + "}"
        experience_latex += "\n\\vspace{3pt}\n"

    # Build education section
    education_latex = ""
    for edu in profile.education or []:
        degree = escape_latex(edu.get("degree", ""))
        field = escape_latex(edu.get("field", ""))
        institution = escape_latex(edu.get("institution", ""))
        year_start = str(edu.get("year_start", ""))
        year_end = str(edu.get("year_end", ""))
        thesis = escape_latex(edu.get("thesis", ""))

        date_range = f"{year_start}--{year_end}" if year_start and year_end else (year_start or "")
        degree_field = f"{degree} in {field}" if degree and field else (degree or field or "")

        thesis_line = f"Thesis: ``{thesis}.''" if thesis else ""
        thesis_part = f"\\smallskip {thesis_line}" if thesis_line else " "

        # Build cventry arguments for education (6 args)
        cventry_args = [
            date_range,
            degree_field,
            institution,
            "",  # location (empty)
            "",  # empty arg
            thesis_part,
        ]
        cventry_str = r"\cventry{" + "}{".join(cventry_args) + "}"
        education_latex += r"\item{" + cventry_str + "}"
        education_latex += "\n\\vspace{3pt}\n"

    # Build languages
    languages = profile.languages or []
    languages_latex = ", ".join([escape_latex(lang) for lang in languages]) if languages else ""

    # Build projects
    projects_highlight = cv_content.get("projects_highlight", [])
    projects_latex = ""
    if projects_highlight:
        projects_latex = "\\section{Projects}\n\\vspace{1pt}\n\\begin{itemize}\n"
        for project in projects_highlight[:4]:
            projects_latex += f"\\item {escape_latex(project)}\n"
        projects_latex += "\\end{itemize}\n"

    # Build publications
    publications = profile.publications or []
    publications_latex = ""
    if publications:
        publications_latex = "\\section{Publications}\n\\vspace{1pt}\n\\begin{itemize}\n"
        for pub in publications[:5]:
            title = escape_latex(pub.get("title", "") if isinstance(pub, dict) else str(pub))
            authors = escape_latex(", ".join(pub.get("authors", [])) if isinstance(pub, dict) else "")
            journal = escape_latex(pub.get("journal", "") if isinstance(pub, dict) else "")
            year = str(pub.get("year", "") if isinstance(pub, dict) else "")
            if title:
                pub_line = title
                if authors:
                    pub_line = f"{authors} ({year}). {pub_line}"
                if journal:
                    pub_line = f"{pub_line}. {journal}"
                publications_latex += f"\\item {pub_line}\n"
        publications_latex += "\\end{itemize}\n"

    # Build awards
    awards = profile.awards or []
    awards_latex = ""
    if awards:
        awards_latex = "\\section{Honors and Awards}\n\\vspace{1pt}\n\\begin{itemize}\n"
        for award in awards:
            awards_latex += f"\\item {{\\textbf{{{escape_latex(award)}}}}}\n"
        awards_latex += "\\end{itemize}\n"

    # Pre-compute conditional strings for the template
    address_line = f"\\address{{{location}}}{{}}{{}}" if location else ""
    phone_line = f"\\phone[mobile]{{{phone}}}" if phone else ""
    email_line = f"\\email{{{email}}}" if email else ""
    linkedin_line = f"\\extrainfo{{\\href{{{linkedin}}}{{LinkedIn}}}}" if linkedin else ""

    # Build skills list
    skills_list_latex = "".join([
        f"\\item \\textbf{{{escape_latex(cat)}}}: {', '.join([escape_latex(s) for s in skills])}\n\n"
        for cat, skills in skill_categories.items() if skills
    ])

    # Build the full LaTeX document using format to avoid f-string issues
    latex_template = r"""%% Tailored CV - {profile_name}
%% Generated for {job_title} at {job_company}
%% Compile with: lualatex

\documentclass[11pt,a4paper,sans]{{moderncv}}
\moderncvstyle{{banking}}
\moderncvcolor{{blue}}

% Force the name and section headings to render in moderncv blue (color1)
\renewcommand*{{\namefont}}{{\fontsize{{34}}{{36}}\bfseries\upshape}}
\colorlet{{firstnamecolor}}{{color1}}
\colorlet{{lastnamecolor}}{{color1}}
\colorlet{{namecolor}}{{color1}}
\renewcommand*{{\sectionstyle}}[1]{{{{\sectionfont\color{{color1}}#1}}}}

\usepackage[utf8]{{inputenc}}
\ifpdftex\usepackage[T1]{{fontenc}}\fi
\AtEndPreamble{{\hypersetup{{
    colorlinks=true,
    linkcolor=blue,
    filecolor=magenta,
    urlcolor=blue,
    pdftitle={{{pdftitle}}},
    pdfpagemode=UseNone,
}}}}
\usepackage[scale=0.80]{{geometry}}
\usepackage{{import}}

% personal data
\name{{{first_name}}}{{{last_name}}}
{address_line}
{phone_line}
{email_line}
{linkedin_line}

\begin{{document}}

\makecvtitle

% ============================================================
%     PROFILE STATEMENT
% ============================================================

\vspace{{6pt}}
\small{{{profile_statement}}}

% ============================================================
%     CORE COMPETENCIES
% ============================================================

\section{{Core Competencies}}
\vspace{{1pt}}
\begin{{itemize}}

{skills_list_latex}

\end{{itemize}}

{experience_section}
{education_section}
{projects_latex}
{publications_latex}
{awards_latex}
{languages_section}

% ============================================================
%     REFERENCES
% ============================================================

\section{{References}}
\vspace{{1pt}}
\begin{{itemize}}
\item{{Available upon request.}}
\end{{itemize}}

\end{{document}}
"""
    # Build conditional sections
    experience_section = ""
    if experience_latex.strip():
        experience_section = r"""% ============================================================
%     PROFESSIONAL EXPERIENCE
% ============================================================

\section{{Professional Experience}}
\vspace{{3pt}}
\begin{{itemize}}

{experience_latex}

\end{{itemize}}""".format(experience_latex=experience_latex)

    education_section = ""
    if education_latex.strip():
        education_section = r"""% ============================================================
%     EDUCATION
% ============================================================

\section{{Education}}
\vspace{{1pt}}
\begin{{itemize}}

{education_latex}

\end{{itemize}}""".format(education_latex=education_latex)

    languages_section = ""
    if languages_latex.strip():
        languages_section = r"""% ============================================================
%     LANGUAGES
% ============================================================

\section{{Languages}}
\vspace{{1pt}}
\begin{{itemize}}
\item {{{languages_latex}}}
\end{{itemize}}""".format(languages_latex=languages_latex)

    latex = latex_template.format(
        profile_name=escape_latex(profile.name),
        job_title=escape_latex(job.title),
        job_company=escape_latex(job.company or 'Unknown Company'),
        pdftitle=escape_latex(profile.name) + " - CV",
        first_name=first_name,
        last_name=last_name,
        address_line=address_line,
        phone_line=phone_line,
        email_line=email_line,
        linkedin_line=linkedin_line,
        profile_statement=profile_statement,
        skills_list_latex=skills_list_latex,
        experience_latex=experience_latex,
        education_latex=education_latex,
        projects_latex=projects_latex,
        publications_latex=publications_latex,
        awards_latex=awards_latex,
        languages_latex=languages_latex,
        experience_section=experience_section,
        education_section=education_section,
        languages_section=languages_section,
    )
    return latex


def render_latex_cover_letter(cl_content: Dict[str, Any], job: Job, profile: CandidateProfile) -> str:
    """Render a tailored cover letter as LaTeX using the custom cover.cls.

    Args:
        cl_content: Dict with opening, body_paragraphs, closing, ps
        job: Job model with title, company, location, etc.
        profile: CandidateProfile with user's full profile data

    Returns:
        LaTeX source code as string
    """
    def escape_latex(text: str) -> str:
        if not text:
            return ""
        return (text
            .replace("\\", "\\textbackslash{}")
            .replace("{", "\\{")
            .replace("}", "\\}")
            .replace("$", "\\$")
            .replace("&", "\\&")
            .replace("%", "\\%")
            .replace("#", "\\#")
            .replace("_", "\\_")
            .replace("^", "\\textasciicircum{}")
            .replace("~", "\\textasciitilde{}")
            .replace("|", "\\textbar{}")
            .replace("<", "\\textless{}")
            .replace(">", "\\textgreater{}")
        )

    # Build name
    name_parts = profile.name.split(" ", 1) if profile.name else ["", ""]
    first_name = escape_latex(name_parts[0])
    last_name = escape_latex(name_parts[1]) if len(name_parts) > 1 else ""

    # Build contact info for header
    location = escape_latex(profile.location or "")
    phone = ""  # Would need from user
    email = ""  # Would need from user
    linkedin = escape_latex(profile.linkedin_headline or "")

    # Company info
    company_name = escape_latex(job.company or "Hiring Team")
    company_location = escape_latex(job.location or "")
    job_title = escape_latex(job.title)

    # Cover letter content
    opening = escape_latex(cl_content.get("opening", ""))
    body_paragraphs = cl_content.get("body_paragraphs", [])
    closing_text = escape_latex(cl_content.get("closing", "Kind regards,"))
    ps = cl_content.get("ps")
    ps_text = f"\\ps{{{escape_latex(ps)}}}" if ps else ""

    # Build body paragraphs
    body_latex = ""
    if body_paragraphs:
        for i, para in enumerate(body_paragraphs):
            body_latex += f"\\lettercontent{{{escape_latex(para)}}}\n\n"

    # Build contact info for namesection (only include non-empty)
    contact_parts = []
    if email:
        contact_parts.append(f"\\href{{mailto:{email}}}{{{email}}}")
    if phone:
        contact_parts.append(phone)
    if linkedin:
        contact_parts.append(f"\\urlstyle{{same}}\\href{{{linkedin}}}{{LinkedIn}}")
    contact_line = " | ".join(contact_parts) if contact_parts else ""

    # Build conditional company info
    company_name_line = f"\\companyname{{{company_name}}}" if company_name else ""
    company_address_line = f"\\companyaddress{{{company_location}}}" if company_location else ""

    latex_template = r"""%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% Cover Letter - {company_name}, {job_title}
% Generated for {profile_name}
% Compile with: xelatex
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

\documentclass[]{{cover}}
\usepackage{{fancyhdr}}

\pagestyle{{fancy}}
\fancyhf{{}}

\rfoot{{Page \thepage \hspace{{0pt}}}}
\thispagestyle{{empty}}
\renewcommand{{\headrulewidth}}{{0pt}}
\begin{{document}}

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
%     TITLE NAME
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
\namesection{{}}{{\Huge{{{first_name} {last_name}}}}}{{{contact_line}}}

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
%     MAIN COVER LETTER CONTENT
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

\currentdate{{\today}}
{company_name_line}
{company_address_line}

\lettercontent{{{opening}}}

{body_latex}

{ps_text}

\begin{{flushright}}
% Note: no trailing \\ inside \closing{{}} - cover.cls appends its own \\, and a
% doubled break triggers "There's no line here to end."
\closing{{{closing_text}}}

\signature{{{first_name} {last_name}}}
\end{{flushright}}
\end{{document}}
"""
    latex = latex_template.format(
        company_name=company_name,
        job_title=job_title,
        profile_name=escape_latex(profile.name),
        first_name=first_name,
        last_name=last_name,
        contact_line=contact_line,
        company_name_line=company_name_line,
        company_address_line=company_address_line,
        opening=opening,
        body_latex=body_latex,
        ps_text=ps_text,
        closing_text=closing_text,
    )
    return latex







