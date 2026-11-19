"""
AI Job Match Engine
Career Portal

Provides explainable, deterministic similarity scoring between candidate profiles
and job postings. Extracts requirements, identifies matched and missing skills,
handles skill variants and equivalencies, analyzes educational alignment,
and generates actionable improvement recommendations.
"""
import re
from typing import Dict, List, Set, Tuple, Any, Optional
from django.conf import settings


# ==============================================================================
# 1. CANONICAL SKILL TAXONOMY & SYNONYM MAPPINGS
# ==============================================================================
# Mapping from canonical skill display name to a set of synonyms, aliases, and variations.
# Every pattern is matched with strict word boundaries or domain-aware tokenization.
CANONICAL_SKILLS_MAP: Dict[str, Set[str]] = {
    # Programming Languages
    "Python": {"python", "python3", "python 3", "python programming", "py"},
    "JavaScript": {"javascript", "js", "ecmascript", "es6", "es2015", "vanilla js"},
    "TypeScript": {"typescript", "ts"},
    "Java": {"java", "core java", "java 8", "java 11", "java 17", "java 21"},
    "C++": {"c++", "cpp", "c plus plus"},
    "C#": {"c#", "csharp", "c sharp", "dotnet c#"},
    "C": {"c language", "c programming"},
    "Go": {"go", "golang", "go language"},
    "Rust": {"rust", "rustlang"},
    "PHP": {"php", "php7", "php8"},
    "Ruby": {"ruby", "ruby on rails", "rails"},
    "Swift": {"swift", "swiftui"},
    "Kotlin": {"kotlin"},
    "Dart": {"dart", "flutter dart"},
    "R": {"r programming", "r language"},
    "SQL": {"sql", "relational database", "rdbms"},

    # Web & Backend Frameworks
    "Django": {"django", "django framework", "python django"},
    "Flask": {"flask", "python flask"},
    "FastAPI": {"fastapi", "fast api"},
    "Spring Boot": {"spring boot", "springboot", "spring framework", "java spring"},
    "Node.js": {"node", "node.js", "nodejs", "node js"},
    "Express.js": {"express", "express.js", "expressjs"},
    "NestJS": {"nestjs", "nest.js"},
    "ASP.NET": {"asp.net", "asp net", "dotnet", ".net core", ".net"},
    "Laravel": {"laravel", "php laravel"},

    # Frontend Libraries & Frameworks
    "React": {"react", "react.js", "reactjs"},
    "Next.js": {"next.js", "nextjs", "next js"},
    "Angular": {"angular", "angularjs", "angular.js"},
    "Vue.js": {"vue", "vue.js", "vuejs"},
    "HTML": {"html", "html5"},
    "CSS": {"css", "css3"},
    "Bootstrap": {"bootstrap", "bootstrap 5", "bootstrap4"},
    "Tailwind CSS": {"tailwind", "tailwind css", "tailwindcss"},
    "Sass / SCSS": {"sass", "scss"},
    "Redux": {"redux", "redux toolkit"},

    # Databases & Caching
    "MySQL": {"mysql", "my-sql"},
    "PostgreSQL": {"postgresql", "postgres", "psql"},
    "SQLite": {"sqlite", "sqlite3"},
    "MongoDB": {"mongodb", "mongo"},
    "Redis": {"redis"},
    "Firebase": {"firebase", "firestore"},
    "Oracle Database": {"oracle db", "oracle sql"},

    # Cloud, DevOps & Tools
    "Git": {"git", "github", "gitlab", "version control"},
    "Docker": {"docker", "docker container", "containerization", "containers"},
    "Kubernetes": {"kubernetes", "k8s"},
    "AWS": {"aws", "amazon web services", "amazon aws"},
    "Azure": {"azure", "microsoft azure"},
    "GCP": {"gcp", "google cloud", "google cloud platform"},
    "Linux": {"linux", "ubuntu", "unix", "bash", "shell scripting"},
    "CI/CD": {"ci/cd", "ci cd", "continuous integration", "jenkins", "github actions"},
    "Nginx": {"nginx"},

    # Architecture & APIs
    "REST API": {"rest", "rest api", "rest apis", "restful", "restful api", "restful apis", "web api", "web apis"},
    "GraphQL": {"graphql"},
    "Microservices": {"microservices", "microservice architecture"},
    "WebSockets": {"websockets", "websocket"},
    "Celery": {"celery"},

    # Mobile App Development
    "Flutter": {"flutter"},
    "React Native": {"react native"},
    "Android Development": {"android", "android sdk"},
    "iOS Development": {"ios", "ios sdk"},

    # Data Science, ML & AI
    "Machine Learning": {"machine learning", "ml"},
    "Deep Learning": {"deep learning", "dl"},
    "Artificial Intelligence": {"artificial intelligence", "ai"},
    "Data Science": {"data science", "data analysis", "data analytics"},
    "Pandas": {"pandas"},
    "NumPy": {"numpy"},
    "Scikit-Learn": {"scikit-learn", "sklearn"},
    "TensorFlow": {"tensorflow"},
    "PyTorch": {"pytorch"},
    "NLP": {"nlp", "natural language processing"},
    "Computer Vision": {"computer vision", "opencv"},

    # Software Engineering & Fundamentals
    "Data Structures & Algorithms": {"dsa", "data structures", "algorithms"},
    "Object-Oriented Programming": {"oop", "object oriented", "oops"},
    "System Design": {"system design"},
    "Unit Testing": {"unit testing", "pytest", "jest", "junit", "testing"},
}

# Related Skill Families:
# If a job requires a generic category (e.g. SQL), specific technologies (e.g. MySQL, PostgreSQL)
# satisfy the requirement.
SKILL_FAMILIES: Dict[str, Set[str]] = {
    "SQL": {"MySQL", "PostgreSQL", "SQLite", "Oracle Database"},
    "REST API": {"Django", "FastAPI", "Express.js", "Spring Boot", "Flask"},
    "Git": {"GitHub"},
    "Cloud Computing": {"AWS", "Azure", "GCP"},
}

# Inverted mapping: variant string -> canonical skill name
VARIANT_TO_CANONICAL: Dict[str, str] = {}
for canonical, variants in CANONICAL_SKILLS_MAP.items():
    VARIANT_TO_CANONICAL[canonical.lower()] = canonical
    for variant in variants:
        VARIANT_TO_CANONICAL[variant.lower()] = canonical

# Degree and Department relevance mapping
TECH_DEGREES = {
    "b.e", "b.e.", "be", "b.tech", "btech", "b.sc", "bsc", "bca", "mca",
    "m.tech", "mtech", "m.sc", "msc", "bachelor", "master", "ph.d", "phd", "diploma"
}

TECH_DEPARTMENTS = {
    "computer science", "cs", "cse", "information technology", "it",
    "software engineering", "computer applications", "data science",
    "artificial intelligence", "ai & ds", "electronics", "ece", "electrical", "eee"
}


# ==============================================================================
# 2. TEXT PROCESSING & SKILL EXTRACTION
# ==============================================================================
def clean_text(text: Optional[str]) -> str:
    """Normalize text into lowercase with uniform spaces."""
    if not text:
        return ""
    return " " + " ".join(text.lower().split()) + " "


def find_canonical_skill(raw_skill_term: str) -> Optional[str]:
    """
    Given a single raw skill phrase (e.g. 'React.js', 'JS', 'Python 3'),
    resolves it to its canonical name ('React', 'JavaScript', 'Python').
    """
    normalized = raw_skill_term.strip().lower()
    if not normalized:
        return None

    # Direct dictionary lookup
    if normalized in VARIANT_TO_CANONICAL:
        return VARIANT_TO_CANONICAL[normalized]

    # Clean non-alphanumeric except +, #, ., /
    cleaned = re.sub(r'[^a-z0-9+#./\s-]', '', normalized).strip()
    if cleaned in VARIANT_TO_CANONICAL:
        return VARIANT_TO_CANONICAL[cleaned]

    # Check substring matches against canonical keys
    for canonical, variants in CANONICAL_SKILLS_MAP.items():
        if cleaned == canonical.lower():
            return canonical
        for variant in variants:
            if cleaned == variant:
                return canonical

    return None


def extract_skills_from_student_profile(skills_text: Optional[str]) -> Tuple[Set[str], List[str]]:
    """
    Parses student skills entered in profile (comma, newline, or semicolon delimited).
    Returns (set of canonical skill names, list of raw cleaned skills).
    """
    if not skills_text:
        return set(), []

    # Split by commas, semicolons, or newlines
    raw_tokens = re.split(r'[,;\n\r]+', skills_text)
    canonical_skills = set()
    raw_cleaned_list = []

    for token in raw_tokens:
        token_clean = token.strip()
        if not token_clean:
            continue
        raw_cleaned_list.append(token_clean)
        canonical = find_canonical_skill(token_clean)
        if canonical:
            canonical_skills.add(canonical)
        else:
            # Title case unrecognized user skill for display
            canonical_skills.add(token_clean.title())

    return canonical_skills, raw_cleaned_list


def extract_skills_from_job_text(job_title: str, job_description: str) -> Tuple[Set[str], Set[str]]:
    """
    Extracts technical skills from both the job title and job description.
    Returns (all_job_skills, title_skills).
    Uses strict word boundaries to eliminate false positives.
    """
    full_text = clean_text(f"{job_title} {job_description}")
    title_text = clean_text(job_title)

    extracted_skills: Set[str] = set()
    title_skills: Set[str] = set()

    # Search each canonical skill and its variants
    for canonical, variants in CANONICAL_SKILLS_MAP.items():
        all_forms = {canonical.lower()} | variants

        # Sort longer variants first to match specific phrases before general words
        sorted_forms = sorted(all_forms, key=len, reverse=True)

        matched_for_canonical = False
        matched_in_title = False

        for variant in sorted_forms:
            # Special case for C, Go, R to prevent false positives
            if variant in {"c", "go", "r"}:
                pattern = rf'(?:^|[\s,;/()\[\]])(?:{re.escape(variant)})(?:[\s,;/()\[\]]|$)'
            elif variant in {"c++", "c#"}:
                pattern = rf'(?:^|[\s,;/()\[\]]){re.escape(variant)}(?:[\s,;/()\[\]]|$)'
            elif variant in {".net", ".net core"}:
                pattern = rf'(?:^|[\s,;/()\[\]]){re.escape(variant)}(?:[\s,;/()\[\]]|$)'
            else:
                pattern = rf'\b{re.escape(variant)}\b'

            if re.search(pattern, full_text, flags=re.IGNORECASE):
                extracted_skills.add(canonical)
                matched_for_canonical = True

            if re.search(pattern, title_text, flags=re.IGNORECASE):
                title_skills.add(canonical)
                matched_in_title = True

            if matched_for_canonical and matched_in_title:
                break

    return extracted_skills, title_skills


# ==============================================================================
# 3. SKILL COMPARISON & MATCHING LOGIC
# ==============================================================================
def compare_skills(student_skills: Set[str], job_skills: Set[str]) -> Tuple[List[str], List[str], float]:
    """
    Compares student's canonical skills against job required skills.
    Returns:
      - matched_skills: list of skill names matched
      - missing_skills: list of job required skills not matched
      - match_ratio: float from 0.0 to 1.0
    Handles canonical aliases and skill family relationships.
    """
    if not job_skills:
        # If job text has no explicit skill keywords, return graceful neutral
        return [], [], 1.0

    matched: List[str] = []
    missing: List[str] = []

    for j_skill in sorted(job_skills):
        is_matched = False

        # 1. Direct canonical match
        if j_skill in student_skills:
            is_matched = True

        # 2. Check skill family compatibility (e.g. Student has MySQL, Job requires SQL)
        if not is_matched and j_skill in SKILL_FAMILIES:
            compatible = SKILL_FAMILIES[j_skill]
            if any(st_skill in compatible for st_skill in student_skills):
                is_matched = True

        # 3. Reverse check (Student has SQL, Job requires MySQL - partial or recognized)
        if not is_matched:
            for parent, children in SKILL_FAMILIES.items():
                if j_skill in children and parent in student_skills:
                    is_matched = True
                    break

        if is_matched:
            matched.append(j_skill)
        else:
            missing.append(j_skill)

    match_ratio = len(matched) / len(job_skills) if job_skills else 1.0
    return matched, missing, match_ratio


# ==============================================================================
# 4. EDUCATION & PROFILE MATCHING
# ==============================================================================
def evaluate_education_match(student, job_title: str, job_desc: str) -> Dict[str, Any]:
    """
    Evaluates education, degree, and department alignment.
    Returns score (0 to 25) and explanation.
    """
    degree = (getattr(student, 'degree', '') or '').strip().lower()
    dept = (getattr(student, 'department', '') or '').strip().lower()
    full_job = clean_text(f"{job_title} {job_desc}")

    score = 0
    max_score = 25
    reasons = []

    # If student provided degree
    if degree:
        is_tech_degree = any(deg in degree for deg in TECH_DEGREES)
        if is_tech_degree:
            score += 12
            reasons.append(f"Relevant technical degree ({student.degree})")
        else:
            score += 7
            reasons.append(f"Degree on file ({student.degree})")
    else:
        reasons.append("Degree not specified in profile")

    # If student provided department
    if dept:
        is_tech_dept = any(d in dept for d in TECH_DEPARTMENTS)
        if is_tech_dept:
            score += 10
            reasons.append(f"Aligned technical department ({student.department})")
        else:
            score += 5
            reasons.append(f"Department on file ({student.department})")
    else:
        reasons.append("Department not specified in profile")

    # College presence
    if getattr(student, 'college', None):
        score += 3

    # Normalize to max_score
    final_score = min(score, max_score)
    status = "Strong" if final_score >= 20 else ("Good" if final_score >= 12 else "Partial")

    return {
        'score': final_score,
        'max_score': max_score,
        'status': status,
        'explanation': ", ".join(reasons) if reasons else "Education credentials evaluated."
    }


def evaluate_profile_readiness(student) -> Dict[str, Any]:
    """
    Evaluates profile completeness and academic standing:
    - CGPA standing
    - Resume on file
    - GitHub / LinkedIn profile
    Score from 0 to 15.
    """
    score = 0
    max_score = 15
    details = []

    # Resume document
    if getattr(student, 'resume', None):
        score += 5
        details.append("Resume verified on file")
    else:
        details.append("Resume not uploaded")

    # CGPA evaluation
    cgpa = getattr(student, 'cgpa', None)
    if cgpa:
        try:
            val = float(cgpa)
            if val >= 7.5 or val >= 75.0:
                score += 5
                details.append(f"Strong academic record (CGPA {val})")
            elif val >= 6.0 or val >= 60.0:
                score += 3
                details.append(f"Good academic standing (CGPA {val})")
            else:
                score += 2
        except (ValueError, TypeError):
            score += 2
    else:
        details.append("CGPA not recorded")

    # GitHub / Professional portfolio
    if getattr(student, 'github', None):
        score += 3
        details.append("GitHub portfolio linked")
    if getattr(student, 'linkedIn', None):
        score += 2
        details.append("LinkedIn profile linked")

    final_score = min(score, max_score)
    return {
        'score': final_score,
        'max_score': max_score,
        'details': details
    }


# ==============================================================================
# 5. RECOMMENDATION & GAP ANALYSIS GENERATOR
# ==============================================================================
def generate_recommendations(
    score: int,
    matched_skills: List[str],
    missing_skills: List[str],
    student_has_skills: bool
) -> Tuple[str, List[str]]:
    """
    Produces actionable AI guidance and a prioritized list of skills to learn.
    """
    if not student_has_skills:
        return (
            "Complete your profile by adding your technical skills, academic degree, "
            "and resume to unlock an accurate AI Job Match Score.",
            []
        )

    # Top recommended skills to learn (max 4)
    recommended_skills = missing_skills[:4]

    if score >= 80:
        if missing_skills:
            rec_text = (
                f"Your profile is an exceptional match for this position! You satisfy the "
                f"primary requirements. Familiarizing yourself with {', '.join(missing_skills[:2])} "
                f"will make your application even more competitive."
            )
        else:
            rec_text = (
                "Outstanding profile match! You meet all identified technical requirements "
                "for this role. We strongly encourage submitting your application."
            )
    elif score >= 60:
        if missing_skills:
            rec_text = (
                f"Your profile matches most core requirements for this role. "
                f"Focusing on {', '.join(missing_skills[:3])} will bridge the gap "
                f"and maximize your interview chances."
            )
        else:
            rec_text = (
                "Good technical alignment with this position. Review the job description "
                "and tailor your resume before applying."
            )
    elif score >= 40:
        if missing_skills:
            rec_text = (
                f"You have foundational skills, but this role requires additional "
                f"competencies including {', '.join(missing_skills[:3])}. "
                f"Consider upskilling in these areas."
            )
        else:
            rec_text = (
                "Partial match. Your background covers some requirements, but key competencies "
                "differ from the job specification."
            )
    else:
        rec_text = (
            "This role primarily requires a different technology stack than listed in your profile. "
            f"Key missing skills include {', '.join(missing_skills[:3]) if missing_skills else 'core role requirements'}. "
            "You may still apply if you have relevant unlisted experience."
        )

    return rec_text, recommended_skills


# ==============================================================================
# 6. EXTERNAL AI API HOOK (FUTURE LLM INTEGRATION)
# ==============================================================================
def run_llm_job_match(student, job, rule_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Hook for future external LLM integration (Gemini / OpenAI).
    Returns None if no API key is configured, so deterministic rule-based analysis takes precedence.
    """
    api_key = getattr(settings, 'GEMINI_API_KEY', None) or getattr(settings, 'OPENAI_API_KEY', None)
    if not api_key:
        return None
    # Hook ready for external API payload formatting
    return None


# ==============================================================================
# 7. MAIN ENGINE ENTRY POINT: CALCULATE JOB MATCH
# ==============================================================================
def calculate_job_match(student: Any, job: Any) -> Dict[str, Any]:
    """
    Main entry point for AI Job Match scoring.
    Accepts student model instance (or mock) and job model instance (or mock).
    Returns a complete, explainable report dictionary.
    """
    # 1. Extract student data
    student_skills_raw = getattr(student, 'skills', '') or ''
    student_canonical_skills, student_raw_skills = extract_skills_from_student_profile(student_skills_raw)
    student_has_skills = bool(student_canonical_skills or student_raw_skills)

    # 2. Extract job requirements
    job_title = getattr(job, 'title', '') or ''
    job_desc = getattr(job, 'description', '') or ''
    job_canonical_skills, title_skills = extract_skills_from_job_text(job_title, job_desc)

    # 3. Compare skills
    matched_skills, missing_skills, skill_match_ratio = compare_skills(
        student_canonical_skills,
        job_canonical_skills
    )

    # Prioritize missing skills: skills present in job title come first
    missing_skills = sorted(
        missing_skills,
        key=lambda s: (0 if s in title_skills else 1, s)
    )

    # 4. Calculate Technical Skill Points (Max 60 points)
    max_skills_pts = 60
    if not student_has_skills:
        skills_pts = 0
    elif not job_canonical_skills:
        # If job text has no recognized tech keywords, give fair partial baseline
        skills_pts = 45 if student_has_skills else 0
    else:
        # Title skill bonus: if student matches skills in title, give weighted prominence
        title_matches = [s for s in matched_skills if s in title_skills]
        title_total = len(title_skills)
        title_weight = (len(title_matches) / title_total) if title_total > 0 else skill_match_ratio

        # Weighted combination: 70% overall skills, 30% title skills
        combined_ratio = (skill_match_ratio * 0.7) + (title_weight * 0.3)
        skills_pts = int(round(combined_ratio * max_skills_pts))

    # 5. Evaluate Education Match (Max 25 points)
    edu_eval = evaluate_education_match(student, job_title, job_desc)
    edu_pts = edu_eval['score']
    max_edu_pts = edu_eval['max_score']

    # 6. Evaluate Profile Readiness (Max 15 points)
    profile_eval = evaluate_profile_readiness(student)
    profile_pts = profile_eval['score']
    max_profile_pts = profile_eval['max_score']

    # 7. Total Score Calculation (0 - 100)
    total_score = skills_pts + edu_pts + profile_pts
    # Bound between 0 and 100
    total_score = max(0, min(100, total_score))

    # If student has no skills listed at all, cap at max 30 to reflect incomplete profile
    if not student_has_skills:
        total_score = min(total_score, 30)

    # 8. Determine Match Level
    if total_score >= 80:
        match_level = "Strong Match"
        level_class = "success"  # green
        level_icon = "bi-patch-check-fill"
        summary_headline = "Your profile matches this job well."
    elif total_score >= 60:
        match_level = "Good Match"
        level_class = "info"  # cyan / blue
        level_icon = "bi-check-circle-fill"
        summary_headline = "Good overall alignment with job requirements."
    elif total_score >= 40:
        match_level = "Partial Match"
        level_class = "warning"  # amber
        level_icon = "bi-exclamation-triangle-fill"
        summary_headline = "Partial match — several key requirements differ."
    else:
        match_level = "Low Match"
        level_class = "secondary"
        level_icon = "bi-info-circle-fill"
        summary_headline = "Profile focuses on different technologies than required."

    # 9. Recommendation & Actionable Guidance
    recommendation_text, recommended_improvements = generate_recommendations(
        total_score,
        matched_skills,
        missing_skills,
        student_has_skills
    )

    # 10. Percentage metrics for individual dimensions
    skills_percentage = int(round((skills_pts / max_skills_pts) * 100)) if max_skills_pts else 0
    edu_percentage = int(round((edu_pts / max_edu_pts) * 100)) if max_edu_pts else 0
    profile_percentage = int(round((profile_pts / max_profile_pts) * 100)) if max_profile_pts else 0

    return {
        'score': total_score,
        'match_level': match_level,
        'level_class': level_class,
        'level_icon': level_icon,
        'summary_headline': summary_headline,
        'recommendation': recommendation_text,
        'recommended_improvements': recommended_improvements,
        
        # Skill Breakdown
        'matched_skills': matched_skills,
        'missing_skills': missing_skills,
        'student_has_skills': student_has_skills,
        'job_has_skills': bool(job_canonical_skills),
        'total_job_skills_count': len(job_canonical_skills),
        
        # Explainable Dimension Points
        'breakdown': {
            'skills': {
                'points': skills_pts,
                'max_points': max_skills_pts,
                'percentage': skills_percentage,
                'label': 'Technical Skills Match',
                'status': 'Evaluated',
            },
            'education': {
                'points': edu_pts,
                'max_points': max_edu_pts,
                'percentage': edu_percentage,
                'label': 'Education & Qualification',
                'status': edu_eval['status'],
                'explanation': edu_eval['explanation'],
            },
            'profile_readiness': {
                'points': profile_pts,
                'max_points': max_profile_pts,
                'percentage': profile_percentage,
                'label': 'Academic & Profile Readiness',
                'status': 'Evaluated',
            },
            # Explicitly mark unavailable database categories
            'experience': {
                'points': None,
                'max_points': None,
                'percentage': None,
                'label': 'Work Experience Match',
                'status': 'Not available',
                'reason': 'Work experience is not recorded in candidate profile database.',
            },
            'projects': {
                'points': None,
                'max_points': None,
                'percentage': None,
                'label': 'Project Relevance',
                'status': 'Not available',
                'reason': 'Project catalog is not recorded in candidate profile database.',
            },
        },
    }
