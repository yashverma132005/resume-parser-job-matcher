import os
import json
from pathlib import Path
from typing import Optional

import pymupdf
from docx import Document
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from groq import Groq

# ---------------- CONFIGURATION ----------------
load_dotenv()

API_KEY = os.getenv("GROQ_API_KEY")

if not API_KEY:
    raise ValueError("GROQ_API_KEY NOT FOUND")

client = Groq(api_key=API_KEY)

MODEL = "openai/gpt-oss-120b"
RESUME_DIR = Path("Resume")


# ---------------- PYDANTIC SCHEMAS ----------------
class Experience(BaseModel):
    company: Optional[str] = None
    role: Optional[str] = None
    duration: Optional[str] = None
    responsibilities: list[str] = Field(default_factory=list)

class Education(BaseModel):
    institution: Optional[str] = None
    degree: Optional[str] = None
    field: Optional[str] = None
    graduation_year: Optional[str] = None

class ResumeSchema(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    skills: list[str] = Field(default_factory=list)
    experience: list[Experience] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)

class JobDescriptionSchema(BaseModel):
    job_title: Optional[str] = None
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    qualifications: list[str] = Field(default_factory=list)
    education_requirements: list[str] = Field(default_factory=list)
    minimum_experience: Optional[str] = None

class MatchResult(BaseModel):
    required_skills_score: int = Field(ge=0, le=100)
    experience_score: int = Field(ge=0, le=100)
    project_score: int = Field(ge=0, le=100)
    education_score: int = Field(ge=0, le=100)
    preferred_skills_score: int = Field(ge=0, le=100)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    summary: str


# ---------------- DOCUMENT EXTRACTION ----------------

def extract_text(file_path: Path) -> str:
    """Extract text from PDF and DOCX files."""
    text = ""

    try:
        if file_path.suffix.lower() == ".pdf":

            with pymupdf.open(file_path) as pdf:
                for page in pdf:
                    text += page.get_text() + "\n"

        elif file_path.suffix.lower() == ".docx":

            document = Document(file_path)

            for paragraph in document.paragraphs:
                text += paragraph.text + "\n"

            for table in document.tables:
                for row in table.rows:
                    text += " | ".join(
                        cell.text for cell in row.cells
                    ) + "\n"

        else:
            raise ValueError("Unsupported file format")

        if not text.strip():
            raise ValueError("No readable text found in document")

        return text.strip()

    except Exception as e:
        print(f"Error reading {file_path.name}: {e}")
        return ""


# ---------------- LLM STRUCTURED PARSING ----------------

def parse_with_llm(text: str, schema, instructions: str):
    """Convert unstructured text into validated Pydantic data."""
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {
                    "role": "system",
                    "content": f"""
                    {instructions}

                    Rules:
                    1. Extract only explicitly available information.
                    2. Never invent missing information.
                    3. Use empty lists for missing list fields.
                    4. Use null for missing optional fields.

                    Return valid JSON matching this schema:
                    {json.dumps(schema.model_json_schema())}
                    """
                },
                {
                    "role": "user",
                    "content": f"DOCUMENT TEXT:\n{text}"
                }
            ],

            response_format={"type": "json_object"},
            temperature=0.1
        )

        result = response.choices[0].message.content

        return schema.model_validate_json(result)

    except Exception as e:
        print(f"LLM parsing error: {e}")
        return None


# ---------------- RESUME AND JD PARSERS ----------------

def parse_resume(resume_text: str):
    return parse_with_llm(
        resume_text,
        ResumeSchema,
        "Extract candidate information from this resume."
    )

def parse_jd(jd_text: str):
    return parse_with_llm(
        jd_text,
        JobDescriptionSchema,
        "Extract job requirements from this job description."
    )


# resume and jd matching function
def match_resume(resume_data: ResumeSchema, jd_data: JobDescriptionSchema):

    comparison_data = {
        "resume": resume_data.model_dump(),
        "job_description": jd_data.model_dump()
    }

    instructions = """
    You are an expert technical recruiter and resume evaluator.
    Compare the candidate's resume with the job description.
    Evaluate each category from 0 to 100:
    1. required_skills_score:
       How well the candidate matches required technical skills.
    2. experience_score:
       Relevant professional experience and practical exposure.
       Do not assume experience that is not mentioned.
    3. project_score:
       Relevance and technical complexity of candidate projects.
    4. education_score:
       Relevance of education and qualifications.
    5. preferred_skills_score:
       How many preferred skills the candidate demonstrates.

    Additional instructions:
    - Do not invent candidate skills or experience.
    - Consider equivalent technologies where appropriate.
    - Missing information should not automatically mean the
      candidate is unqualified.
    - Identify matched and missing required skills.
    - Provide genuine strengths and weaknesses.
    - Keep scores realistic and evidence-based.
    """

    return parse_with_llm(
        json.dumps(comparison_data),
        MatchResult,
        instructions
    )


# score calculation function

def calculate_score(result: MatchResult) -> float:
    score = (
        result.required_skills_score * 0.35 +
        result.experience_score * 0.25 +
        result.project_score * 0.20 +
        result.education_score * 0.10 +
        result.preferred_skills_score * 0.10
    )
    return round(score, 2)


# display matching results

def display_results(file_name: str, result: MatchResult):

    score = calculate_score(result)

    print("\n" + "=" * 55)
    print(f" CANDIDATE: {file_name}")
    print("=" * 55)

    print(f"\n OVERALL MATCH SCORE: {score}/100")

    print("\n SCORE BREAKDOWN")
    print("-" * 35)

    print(f"Required Skills    : {result.required_skills_score}/100")
    print(f"Experience         : {result.experience_score}/100")
    print(f"Projects           : {result.project_score}/100")
    print(f"Education          : {result.education_score}/100")
    print(f"Preferred Skills   : {result.preferred_skills_score}/100")

    print("\n MATCHED SKILLS")
    for skill in result.matched_skills:
        print(f"  + {skill}")

    print("\n MISSING SKILLS")
    for skill in result.missing_skills:
        print(f"  - {skill}")

    print("\n STRENGTHS")
    for strength in result.strengths:
        print(f"  + {strength}")

    print("\n WEAKNESSES")
    for weakness in result.weaknesses:
        print(f"  - {weakness}")

    print("\n SUMMARY")
    print(result.summary)

    print("=" * 55)


# ---------------- MAIN ----------------

if __name__ == "__main__":

    if not RESUME_DIR.exists():
        print("Resume folder not found!")
        exit()

    print("\nPaste your Job Description.")
    print("Type END on a new line when finished:\n")

    jd_lines = []

    while True:
        line = input()
        if line.strip() == "END":
            break
        jd_lines.append(line)

    jd_text = "\n".join(jd_lines)

    jd_data = parse_jd(jd_text)

    if not jd_data:
        print("Could not parse Job Description.")
        exit()

    print(f"\nJD Parsed: {jd_data.job_title}")

    candidates = []

    for file in RESUME_DIR.iterdir():

        if file.suffix.lower() not in [".pdf", ".docx"]:
            continue

        print(f"\nProcessing: {file.name}")

        resume_text = extract_text(file)

        if not resume_text:
            continue

        resume_data = parse_resume(resume_text)

        if not resume_data:
            continue

        result = match_resume(resume_data, jd_data)

        if not result:
            continue

        score = calculate_score(result)

        candidates.append({
            "name": resume_data.name or file.name,
            "file": file.name,
            "score": score,
            "result": result
        })

    candidates.sort(
        key=lambda candidate: candidate["score"],
        reverse=True
    )

    print("\n\n CANDIDATE RANKING")

    for rank, candidate in enumerate(candidates, start=1):
        print(
            f"{rank}. {candidate['name']} "
            f"| {candidate['score']}/100"
        )

    for candidate in candidates:
        display_results(
            candidate["file"],
            candidate["result"]
        )

    if not candidates:
        print("\nNo candidates could be evaluated.")