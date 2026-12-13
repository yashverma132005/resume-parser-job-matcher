# Resume Parser and Job Matcher

A command-line tool that extracts information from PDF and DOCX resumes, compares each candidate with a job description, and ranks candidates by an evidence-based match score. It uses the Groq API to parse documents into structured data and evaluate the matches.

## Features

- Reads `.pdf` and `.docx` resumes from the `Resume/` folder.
- Accepts a job description pasted into the terminal.
- Extracts candidate details, skills, experience, education, projects, and certifications.
- Scores each resume across required skills, experience, projects, education, and preferred skills.
- Prints a weighted score, strengths, weaknesses, matched and missing skills, and a ranked candidate list.

## Requirements

- Python 3.11 or newer
- A [Groq API key](https://console.groq.com/keys)
- [uv](https://docs.astral.sh/uv/) for the setup commands below

## Setup

Clone the repository, then install its dependencies:

```bash
uv sync
```

Create a `.env` file in the project root and add your Groq API key:

```dotenv
GROQ_API_KEY=your_groq_api_key
```

Put the resumes you want to evaluate in the `Resume/` folder. The program accepts PDF and DOCX files. The folder is for local input; its contents are excluded from Git.

## Run

From the project root:

```bash
uv run python main.py
```

Paste the job description into the terminal. When you have finished, enter `END` on its own line. The tool will parse the job description, process supported resumes in `Resume/`, and print candidates in descending score order.

## Match score

The overall score is a weighted average of the category scores:

| Category | Weight |
| --- | ---: |
| Required skills | 35% |
| Relevant experience | 25% |
| Projects | 20% |
| Education | 10% |
| Preferred skills | 10% |

Each category is scored from 0 to 100 by the model. The overall score is calculated from those category scores.

## Notes

- The current implementation uses the `openai/gpt-oss-120b` model through Groq.
- Text is extracted directly from PDFs and DOCX files. Image-only or scanned PDFs may not produce readable text because OCR is not implemented.
- Resume contents and the pasted job description are sent to Groq for parsing and evaluation. Use documents only when you are authorized to process them, and review results before making hiring decisions.
- The tool provides a comparative aid, not an automated hiring decision.
