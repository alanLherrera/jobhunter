"""
Turning the HTML soup in a job posting into plain readable text.
"""

import html
import re


def to_text(raw):
    """
    '&lt;p&gt;Hi&lt;/p&gt;'  ->  'Hi'

    re.sub(pattern, replacement, text) finds every match of a pattern and
    swaps it out. The patterns here are 'regular expressions':
        <[^>]+>   an angle bracket, then anything that isn't '>', then '>'
                  ... in other words, an HTML tag.
    """
    if not raw:
        return ""

    text = html.unescape(raw)      # &lt;p&gt;  ->  <p>
    text = html.unescape(text)     # Greenhouse escapes twice, so unescape twice

    # Kill script/style blocks entirely, contents and all.
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text,
                  flags=re.DOTALL | re.IGNORECASE)

    # Tags that mean "line break" become real line breaks...
    text = re.sub(r"<br\s*/?>|</p>|</li>|</div>|</h[1-6]>", "\n", text,
                  flags=re.IGNORECASE)
    # ...every other tag just disappears.
    text = re.sub(r"<[^>]+>", " ", text)

    text = html.unescape(text)                 # &amp;nbsp; leftovers
    text = text.replace("\xa0", " ")           # non-breaking space
    text = re.sub(r"[ \t]+", " ", text)        # squash runs of spaces
    text = re.sub(r"\n\s*\n+", "\n\n", text)   # squash blank lines
    return text.strip()
