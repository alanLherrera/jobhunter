"""Decides which jobs are worth Alan's attention."""

from jobhunter.config import (
    ROLE_KEYWORDS, EXCLUDE_KEYWORDS, SENIOR_LEVELS,
    LOCATION_KEYWORDS, NOT_MY_COUNTRY,
)


def split_into_words(text):
    cleaned = text.lower()
    for junk in "(),-–—/|":
        cleaned = cleaned.replace(junk, " ")
    return cleaned.split()


def as_padded_words(text):
    """' Software Engineer II ' -> ' software engineer ii ' so whole-word
    matching works and 'engineer i' doesn't match 'engineer ii'."""
    return " " + " ".join(split_into_words(text)) + " "


def title_is_interesting(title):
    lowered = title.lower()
    padded = as_padded_words(title)

    wanted = any(f" {keyword} " in padded for keyword in ROLE_KEYWORDS)
    too_senior = any(keyword in lowered for keyword in EXCLUDE_KEYWORDS)
    high_level = any(word in SENIOR_LEVELS for word in split_into_words(title))

    return wanted and not too_senior and not high_level


def location_is_good(job):
    haystack = (job.location + " " + job.title).lower()

    if any(country in haystack for country in NOT_MY_COUNTRY):
        return False
    if job.remote:
        return True
    return any(keyword in job.location.lower() for keyword in LOCATION_KEYWORDS)


def is_internship(title):
    padded = as_padded_words(title)
    return any(f" {word} " in padded for word in ("intern", "internship", "co-op"))


def internship_is_good(job):
    """
    Internships play by different rules: seniority doesn't apply, and any
    US city is fine -- students relocate for a summer. The source already
    filtered category and season, so here we only reject foreign postings.
    """
    haystack = (job.location + " " + job.title).lower()
    return not any(country in haystack for country in NOT_MY_COUNTRY)


def keep(job):
    """The single question: is this job worth showing Alan?"""
    if is_internship(job.title):
        return internship_is_good(job)
    return title_is_interesting(job.title) and location_is_good(job)
