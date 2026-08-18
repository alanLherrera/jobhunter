"""
The ONE shape every job in our program takes, no matter which board it came from.
"""

from dataclasses import dataclass


@dataclass
class Job:
    source: str        # "greenhouse" | "lever" | "ashby"
    company: str       # "shieldai"
    job_id: str        # the board's own id, so we can recognise it later
    title: str         # "Technical Support Engineer I"
    location: str      # "Remote - United States"
    url: str           # where a human goes to apply
    remote: bool       # True if it can be done from anywhere

    # Filled in later by scoring.py. Defaults let us build a Job without them.
    score: int = 0
    reasons: str = ""
    description: str = ""

    def key(self):
        """
        The three things that together identify this job forever.
        Titles get edited and locations get rewritten, but the board's own
        id never changes -- so THIS is how we recognise a job we've seen.
        """
        return (self.source, self.company, self.job_id)

    def __str__(self):
        """How a Job prints itself."""
        tag = "REMOTE" if self.remote else self.location
        return f"{self.score:4}  [{self.company}] {self.title}  ({tag})"
