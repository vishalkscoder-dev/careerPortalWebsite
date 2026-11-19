"""
Unit Tests for AI Job Match Score Engine
Career Portal

Validates all 10 required test scenarios:
  1. Strong Match
  2. Partial Match (with missing skills)
  3. Different Technology (no false positives)
  4. Skill Variations & Equivalencies (JS <-> JavaScript, React <-> React.js)
  5. Missing Student Profile (no crashes, helpful guidance)
  6. Missing Job Requirements (empty description, no crashes)
  7. No Experience Field (marked unavailable, not assumed 0)
  8. Existing Apply Button & context integrity
  9. Different Students viewing same job (differentiated scores)
  10. Same Student viewing different jobs (differentiated scores)
"""
from unittest.mock import MagicMock
from django.test import SimpleTestCase
from jobs.matching import (
    calculate_job_match,
    find_canonical_skill,
    extract_skills_from_student_profile,
    extract_skills_from_job_text,
    compare_skills,
)


class AIJobMatchScoreUnitTests(SimpleTestCase):

    def _create_mock_student(self, skills="", degree="B.E", dept="Computer Science", cgpa=8.5, has_resume=True):
        student = MagicMock()
        student.id = 101
        student.name = "Test Candidate"
        student.skills = skills
        student.degree = degree
        student.department = dept
        student.college = "Engineering College"
        student.cgpa = cgpa
        student.github = "https://github.com/candidate"
        student.linkedIn = "https://linkedin.com/in/candidate"
        student.resume = "resumes/candidate.pdf" if has_resume else None
        return student

    def _create_mock_job(self, title, description, salary="₹6 LPA", location="Bangalore"):
        job = MagicMock()
        job.id = 202
        job.title = title
        job.description = description
        job.salary = salary
        job.location = location
        job.lastDateApply = None
        job.company = MagicMock()
        job.company.companyName = "Tech Innovations"
        job.company.logo = None
        return job

    # --------------------------------------------------------------------------
    # TEST 1 — Strong Match
    # --------------------------------------------------------------------------
    def test_01_strong_match(self):
        """Student with all required skills should receive a high score (>= 80%) and Strong Match."""
        student = self._create_mock_student(
            skills="Python, Django, MySQL, HTML, CSS, Git"
        )
        job = self._create_mock_job(
            title="Python Django Developer",
            description="Looking for a Python Developer with Django, MySQL, HTML, CSS and Git experience."
        )

        result = calculate_job_match(student, job)

        self.assertGreaterEqual(result['score'], 80)
        self.assertEqual(result['match_level'], "Strong Match")
        self.assertIn("Python", result['matched_skills'])
        self.assertIn("Django", result['matched_skills'])
        self.assertIn("MySQL", result['matched_skills'])
        self.assertEqual(len(result['missing_skills']), 0)

    # --------------------------------------------------------------------------
    # TEST 2 — Partial Match
    # --------------------------------------------------------------------------
    def test_02_partial_match(self):
        """Student has subset of skills. Missing skills identified; score reflects partial alignment."""
        student = self._create_mock_student(
            skills="Python, Django, MySQL"
        )
        job = self._create_mock_job(
            title="Backend Python Developer",
            description="Requires Python, Django, MySQL, Docker, AWS, and REST API."
        )

        result = calculate_job_match(student, job)

        self.assertIn("Python", result['matched_skills'])
        self.assertIn("Django", result['matched_skills'])
        self.assertIn("MySQL", result['matched_skills'])

        # Missing skills must be captured
        self.assertIn("Docker", result['missing_skills'])
        self.assertIn("AWS", result['missing_skills'])
        self.assertIn("REST API", result['missing_skills'])

        # Score should reflect partial match (lower than test 1)
        self.assertLess(result['score'], 85)
        self.assertGreaterEqual(result['score'], 45)
        self.assertIn(result['match_level'], ["Good Match", "Partial Match"])

    # --------------------------------------------------------------------------
    # TEST 3 — Different Technology
    # --------------------------------------------------------------------------
    def test_03_different_technology(self):
        """Student with Python/Django viewing Java/Spring Boot job receives low score and no false matches."""
        student = self._create_mock_student(
            skills="Python, Django"
        )
        job = self._create_mock_job(
            title="Java Spring Boot Developer",
            description="We are hiring a Java developer with Spring Boot, Hibernate, and Maven expertise."
        )

        result = calculate_job_match(student, job)

        # Must not falsely match Python or Django
        self.assertNotIn("Python", result['matched_skills'])
        self.assertNotIn("Django", result['matched_skills'])
        self.assertIn("Java", result['missing_skills'])
        self.assertIn("Spring Boot", result['missing_skills'])

        # Score must be low
        self.assertLess(result['score'], 50)
        self.assertEqual(result['match_level'], "Low Match")

    # --------------------------------------------------------------------------
    # TEST 4 — Skill Variations & Equivalencies
    # --------------------------------------------------------------------------
    def test_04_skill_variations(self):
        """Recognizes JS as JavaScript and React as React.js."""
        # Check canonical mapping directly
        self.assertEqual(find_canonical_skill("JS"), "JavaScript")
        self.assertEqual(find_canonical_skill("JavaScript"), "JavaScript")
        self.assertEqual(find_canonical_skill("React"), "React")
        self.assertEqual(find_canonical_skill("React.js"), "React")
        self.assertEqual(find_canonical_skill("ReactJS"), "React")

        student = self._create_mock_student(
            skills="JS, React"
        )
        job = self._create_mock_job(
            title="Frontend React Developer",
            description="Seeking Frontend engineer with JavaScript and React.js."
        )

        result = calculate_job_match(student, job)

        self.assertIn("JavaScript", result['matched_skills'])
        self.assertIn("React", result['matched_skills'])
        self.assertEqual(len(result['missing_skills']), 0)
        self.assertGreaterEqual(result['score'], 75)

    # --------------------------------------------------------------------------
    # TEST 5 — Missing Student Profile
    # --------------------------------------------------------------------------
    def test_05_missing_student_profile(self):
        """Student has no skills or incomplete profile; handles gracefully without crashing."""
        student = self._create_mock_student(
            skills="",
            degree="",
            dept="",
            cgpa=None,
            has_resume=False
        )
        job = self._create_mock_job(
            title="Python Developer",
            description="Looking for Python and Django."
        )

        result = calculate_job_match(student, job)

        self.assertFalse(result['student_has_skills'])
        self.assertEqual(result['matched_skills'], [])
        self.assertIn("Complete your profile", result['recommendation'])
        self.assertLessEqual(result['score'], 30)

    # --------------------------------------------------------------------------
    # TEST 6 — Missing Job Requirements
    # --------------------------------------------------------------------------
    def test_06_missing_job_requirements(self):
        """Job has empty or non-technical description; handles gracefully without crashing."""
        student = self._create_mock_student(
            skills="Python, Django"
        )
        job = self._create_mock_job(
            title="General Trainee",
            description=""
        )

        result = calculate_job_match(student, job)

        self.assertIsInstance(result['score'], int)
        self.assertGreaterEqual(result['score'], 0)
        self.assertLessEqual(result['score'], 100)

    # --------------------------------------------------------------------------
    # TEST 7 — No Experience Field in Database
    # --------------------------------------------------------------------------
    def test_07_no_experience_field(self):
        """Experience & Projects marked as unavailable in DB; not assumed to be zero."""
        student = self._create_mock_student(
            skills="Python, Django"
        )
        job = self._create_mock_job(
            title="Python Developer",
            description="Python and Django role."
        )

        result = calculate_job_match(student, job)

        # Experience breakdown must explicitly show 'Not available'
        exp_breakdown = result['breakdown']['experience']
        self.assertEqual(exp_breakdown['status'], "Not available")
        self.assertIsNone(exp_breakdown['points'])

        proj_breakdown = result['breakdown']['projects']
        self.assertEqual(proj_breakdown['status'], "Not available")
        self.assertIsNone(proj_breakdown['points'])

    # --------------------------------------------------------------------------
    # TEST 8 — Existing Apply Button & Template Context Integrity
    # --------------------------------------------------------------------------
    def test_08_apply_button_and_context_integrity(self):
        """Ensures report contains all UI fields and does not interfere with job or apply."""
        student = self._create_mock_student(skills="Python, Django")
        job = self._create_mock_job(title="Python Developer", description="Python Django")

        result = calculate_job_match(student, job)

        # Check required schema keys for UI template
        self.assertIn('score', result)
        self.assertIn('match_level', result)
        self.assertIn('level_class', result)
        self.assertIn('level_icon', result)
        self.assertIn('matched_skills', result)
        self.assertIn('missing_skills', result)
        self.assertIn('recommendation', result)
        self.assertIn('breakdown', result)

    # --------------------------------------------------------------------------
    # TEST 9 — Different Students Viewing Same Job
    # --------------------------------------------------------------------------
    def test_09_different_students_differentiated_scores(self):
        """Student A (Python) and Student B (Java) receive differentiated scores for Python role."""
        job = self._create_mock_job(
            title="Senior Python Django Engineer",
            description="Must know Python, Django, REST API, PostgreSQL."
        )

        student_a = self._create_mock_student(skills="Python, Django, PostgreSQL, REST API")
        student_b = self._create_mock_student(skills="Java, Spring Boot, Oracle Database")

        result_a = calculate_job_match(student_a, job)
        result_b = calculate_job_match(student_b, job)

        self.assertGreater(result_a['score'], result_b['score'])
        self.assertIn("Python", result_a['matched_skills'])
        self.assertNotIn("Python", result_b['matched_skills'])

    # --------------------------------------------------------------------------
    # TEST 10 — Same Student Viewing Different Jobs
    # --------------------------------------------------------------------------
    def test_10_same_student_different_jobs_differentiated_scores(self):
        """Same student viewing a Python job vs a Java job receives differentiated scores."""
        student = self._create_mock_student(
            skills="Python, Django, MySQL, Git"
        )

        job_python = self._create_mock_job(
            title="Python Django Developer",
            description="Requires Python, Django, MySQL, and Git."
        )

        job_java = self._create_mock_job(
            title="Java Backend Engineer",
            description="Requires Java, Spring Boot, Kubernetes, and Docker."
        )

        result_python = calculate_job_match(student, job_python)
        result_java = calculate_job_match(student, job_java)

        # Score for Python job must be significantly higher than Java job
        self.assertGreater(result_python['score'], result_java['score'])
        self.assertGreaterEqual(result_python['score'] - result_java['score'], 30)
