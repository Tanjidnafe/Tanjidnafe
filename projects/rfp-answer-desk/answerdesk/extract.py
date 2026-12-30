"""Find the requirements in the text of an RFP (request for proposal).

The rules are plain regular expressions, so every decision can be explained.
Nothing is hidden: sentences that are left out are returned too, and the
review screen lets a person add them back.
"""

import re
from dataclasses import dataclass

KINDS = {"must": "Mandatory", "should": "Wanted", "question": "Question"}


@dataclass
class Sentence:
    text: str
    section: str
    kind: str | None  # None means "not a requirement"


NUMBER = re.compile(r"^\(?(?:\d+(?:\.\d+)+|\d+[.)]|[A-Z]{1,3}[-.]?\d+(?:\.\d+)*[.):]?|[a-zA-Z][.)]|\d+\))\s+")
BULLET = re.compile(r"^(?:[-*•▪◦‣–—o]\s+|\[\s?\]\s*)")
SENTENCE_END = re.compile(r"(?<=[.?!])[\"')]?\s+(?=[\"'(]?[A-Z0-9])")
ABBREVIATION = re.compile(r"\b(?:e\.g|i\.e|etc|no|mr|mrs|ms|dr|st|ltd|approx|incl|vs|[a-z])\.$", re.I)

# "Describe...", "Please provide...": the client wants information back.
REQUEST = re.compile(
    r"^(?:please\s+|kindly\s+|can you\s+|bidders?\s+(?:must|shall|should)\s+)?"
    r"(?:describe|explain|tell us|set out|provide|confirm|outline|list|give|state|"
    r"detail|specify|summari[sz]e|indicate|walk us through|show us|let us know|share)\b", re.I)

MUST = re.compile(
    r"\b(?:must|shall|mandatory|essential|has to|have to|needs? to|(?:is|are) required|"
    r"requires?|we need|we(?:'ll| will) need|cannot accept|non-negotiable)\b", re.I)
SHOULD = re.compile(
    r"\b(?:should|ideally|preferabl[ey]|preferred|desirable|optional|nice to have|"
    r"would (?:be (?:great|good|nice|helpful|useful|a plus|an advantage)|like|love|rather|prefer|"
    r"help|make a (?:big |real )?difference|welcome|appreciate)|(?:we|they|i)'d (?:like|rather|prefer|"
    r"appreciate|welcome)|bonus)\b", re.I)
WILL = re.compile(
    r"\b(?:the\s+)?(?:supplier|contractor|vendor|provider|system|solution|software|platform|"
    r"service|bidder|you)\s+will\b", re.I)

# Instructions about the bid itself, not about the work.
BID = r"(?:tenders?|proposals?|bids?|quotations?|quotes?|submissions?|responses?|offers?|applications?|clarifications?|clarification questions|envelopes?)"
ABOUT_BID = re.compile(
    rf"\b{BID}\b[^.?!]{{0,60}}\b(?:must|shall|should|will|may|need to|to)\b[^.?!]{{0,40}}\b"
    r"(?:submitted|received|sent|emailed|delivered|uploaded|marked|addressed|signed|include|contain|"
    r"raised|scored|evaluated|assessed|rejected|disqualified|treated|considered|valid|exceed|"
    r"no longer|limited|written|arrive|reach|be in|follow)\b"
    rf"|\b(?:email|send|submit|return|upload)\s+(?:your|the|all|a|one|completed?)\b[^.?!]{{0,40}}\b{BID}\b"
    r"|\bclosing date\b|\bnot bound to accept\b|\blate (?:tenders|bids|proposals)\b"
    r"|\bprinted copies\b", re.I)
SKIP_SECTION = re.compile(
    r"\b(?:instructions?|submi(?:t|ssion|tting)|sending us|how to (?:apply|respond|reply)|evaluat|"
    r"scoring|award criteria|selection|closing|key dates|background|introduction|definitions?|"
    r"who we are|about us|next steps)\b", re.I)


def _clean(line):
    line = line.replace("\u00a0", " ").replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", line).strip()


def _strip_marks(line):
    """Remove a bullet and a clause number: '- 3.1 The...' becomes 'The...'."""
    line = BULLET.sub("", line)
    return NUMBER.sub("", line)


def _is_heading(line):
    if line.startswith("#"):
        return True
    if BULLET.match(line) or len(line) > 90 or line[-1] in ".?!;,":
        return False
    words = _strip_marks(line).split()
    if not words or len(words) > 10 or MUST.search(line):
        return False
    return line.isupper() or line.endswith(":") or words[0][0].isupper()


def _join_wrapped(lines):
    """Put back together lines that a PDF or an email broke in the middle."""
    joined = []
    for line in lines:
        previous = joined[-1] if joined else ""
        if (line and previous and previous[-1] not in ".?!:;" and line[0].islower()
                and not previous.startswith("#") and not NUMBER.match(line) and not BULLET.match(line)):
            joined[-1] = previous + " " + line
        else:
            joined.append(line)
    return [line for line in joined if line]


def _split_sentences(line):
    parts, start = [], 0
    for match in SENTENCE_END.finditer(line):
        if ABBREVIATION.search(line[start:match.start()]):
            continue
        parts.append(line[start:match.end()].strip())
        start = match.end()
    parts.append(line[start:].strip())
    return [part for part in parts if part]


def classify(sentence, section=""):
    """Return 'must', 'should', 'question' or None for one sentence."""
    if len(sentence.split()) < 3 or ABOUT_BID.search(sentence):
        return None
    skip = bool(SKIP_SECTION.search(section))
    if sentence.endswith("?") or REQUEST.match(sentence):
        return None if skip and not sentence.endswith("?") else "question"
    if skip:
        return None
    if MUST.search(sentence):
        return "must"
    if SHOULD.search(sentence):
        return "should"
    if WILL.search(sentence):
        return "must"
    return None


def read_sentences(text):
    """Split an RFP into sentences and label each one."""
    result, section = [], ""
    for line in _join_wrapped([_clean(line) for line in text.splitlines()]):
        if _is_heading(line):
            section = _strip_marks(line.lstrip("# ")).rstrip(":").strip()
            continue
        for sentence in _split_sentences(_strip_marks(line)):
            result.append(Sentence(sentence, section, classify(sentence, section)))
    return result
