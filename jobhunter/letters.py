"""
Writing a tailored cover letter for one specific job, using Claude.
"""

import os

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()                      # pull .env into the environment

MODEL = "claude-opus-5"
MAX_DESCRIPTION = 6000             # trim giant postings to control cost


# ---------------------------------------------------------------------------
# THE PROMPT — this is the real work. The Python below is just plumbing.
# ---------------------------------------------------------------------------

SYSTEM = """You write cover letters for one specific person: Alan Herrera.

HARD RULES. Breaking any of these makes the letter worse than useless:
1. Every factual claim must come from the RESUME below. Never invent an
   employer, a date, a number, a technology, or a responsibility. If it is
   not in the resume, it does not go in the letter.
2. Where Alan does not have something the job asks for, do not claim it and
   do not apologize for it. Spend the words on what he does have.
3. No placeholders, ever. Never write [Company], [Role], or "your company".
   Use the real names you were given.

STYLE:
- 200 to 280 words. Three or four short paragraphs.
- Plain text only. No markdown, no headings, no bullet points.
- Open with the single strongest connection between Alan's background and
  THIS job. Never open with "I am writing to express my interest in".
- Refer to at least one concrete detail from the job description, so it is
  obvious this letter was not mass-produced.
- Write like a capable person talking, not like a template. Short sentences.
  Never use: leverage, synergy, passionate about, I believe I would be a
  great fit, dynamic, fast-paced environment.
- Close with one plain, confident sentence. Do not beg or over-thank.

Output the letter body only. No greeting line, no signature, no commentary."""


def render_resume(profile):
    """Flatten the TOML resume into plain text Claude can read."""
    resume = profile["resume"]
    lines = ["SUMMARY", resume["summary"].strip(), "", "EXPERIENCE"]

    for job in resume["jobs"]:
        lines.append(f"{job['title']} - {job['company']} "
                     f"({job['dates']}, {job['place']})")
        lines += [f"  - {bullet}" for bullet in job["bullets"]]

    lines += ["", "PROJECTS"]
    for project in resume["projects"]:
        lines.append(f"{project['name']} [{project['stack']}] {project['year']}")
        lines += [f"  - {bullet}" for bullet in project["bullets"]]

    lines += ["", "EDUCATION"]
    for school in resume["education"]:
        lines.append(f"{school['school']} - {school['detail']} ({school['dates']})")

    lines += ["", "OTHER", "  - Fluent in English and Spanish.",
              "  - Based in San Diego, CA."]
    return "\n".join(lines)


def build_request(job, profile):
    """The user message: this job, plus who Alan is."""
    description = (job["description"] or "")[:MAX_DESCRIPTION]

    return f"""Write a cover letter for this job.

=== THE JOB ===
Company:  {job['company']}
Title:    {job['title']}
Location: {job['location']}

Job description:
{description}

=== RESUME (the only facts you may use) ===
{render_resume(profile)}"""


def write_letter(job, profile):
    """Ask Claude for a letter. Returns the text."""
    key = os.environ.get("ANTHROPIC_API_KEY", "")

    # Check the shape AND that it isn't still the placeholder. A validity
    # check that accepts the invalid value is not a validity check.
    if not key.startswith("sk-ant-") or "paste-your-key" in key:
        raise RuntimeError(
            "No real API key yet. Open the .env file and replace the "
            "placeholder line with your key from console.anthropic.com:\n"
            "    ANTHROPIC_API_KEY=sk-ant-..."
        )

    client = Anthropic()          # reads ANTHROPIC_API_KEY from the environment

    response = client.messages.create(
        model=MODEL,
        max_tokens=4000,          # room for Claude's thinking AND the letter
        system=SYSTEM,            # the rules, same for every job
        messages=[                # the specifics, different every job
            {"role": "user", "content": build_request(job, profile)},
        ],
    )

    # The reply comes back as a list of blocks; keep the text ones.
    return "\n".join(block.text for block in response.content
                     if block.type == "text").strip()
