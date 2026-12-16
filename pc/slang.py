"""Swearing translated at its own strength by the engines that take no instructions (OPUS-MT, Google Translate).

The AI engines are told so in their prompt (translation.SYSTEM). OPUS-MT and Google Translate soften some swearing
("Fuck you!" -> "Canın cehenneme!", "Oh, shit." -> "Kahretsin.") or drop it ("Don't fucking move!" -> "Sakın
kıpırdama!", "What the fuck?" -> "Bu da ne?"). Sentence by sentence:
1. READY: common swearing lines translated by hand, used instead of the engine's translation.
2. RULES: when the English swears, a softened word in the translation is replaced by swearing of the same strength.
3. An intensifier the translation dropped ("fucking", "the fuck") comes back as "lan" at the end of the sentence.
A sentence that does not swear is never touched, nor is "shit" meaning "stuff" ("there's shit there" -> "orada bir
şeyler var").
"""
from __future__ import annotations

import re

import textutil as M

# English (any case and punctuation) -> Turkish without the end punctuation, which is taken from the English.
_READY = {
    "Fuck": "Siktir",
    "Oh, fuck": "Hassiktir",
    "Fuck me": "Hassiktir",
    "Holy fuck": "Hassiktir",
    "Fucking hell": "Hassiktir",
    "Jesus fucking Christ": "Hassiktir",
    "Aw, fuck": "Hay sikeyim",
    "Ah, fuck": "Hay sikeyim",
    "Ugh, fuck": "Hay sikeyim",
    "Fuck you": "Siktir git",
    "Fuck off": "Siktir git",
    "Go fuck yourself": "Siktir git",
    "Fuck that": "Siktir et",
    "Fuck this": "Siktir et bunu",
    "Fuck this shit": "Siktir et bu boku",
    "What the fuck": "Ne oluyor amına koyayım",
    "What the fuck is this": "Bu ne amına koyayım",
    "What the fuck was that": "O neydi amına koyayım",
    "Shut the fuck up": "Kapa çeneni amına koyayım",
    "Get the fuck out": "Siktir git",
    "Get the fuck out of here": "Siktir git buradan",
    "Get the fuck outta here": "Siktir git buradan",
    "Motherfucker": "Orospu çocuğu",
    "You motherfucker": "Seni orospu çocuğu",
    "Son of a bitch": "Orospu çocuğu",
    "You son of a bitch": "Seni orospu çocuğu",
    "Shit": "Siktir",
    "Oh, shit": "Hassiktir",
    "Holy shit": "Hassiktir",
    "Aw, shit": "Hay sikeyim",
    "Ah, shit": "Hay sikeyim",
    "Ugh, shit": "Hay sikeyim",
    "Bullshit": "Hassiktir oradan",
    "Piece of shit": "Bok parçası",
    "You piece of shit": "Seni bok parçası",
    "I don't give a fuck": "Sikimde değil",
    "I don't give a shit": "Sikimde değil",
    "Who gives a fuck": "Kimin sikinde",
    "Who gives a shit": "Kimin sikinde",
    "Asshole": "Göt herif",
    "You asshole": "Seni göt herif",
    "Dickhead": "Yavşak",
}
READY = {M.text_key(en): tr for en, tr in _READY.items()}

_I = re.IGNORECASE
SWEARS = re.compile(r"\bf+u+c+k|\bmotherf|\bshit|\bbullshit", _I)
INTENSIFIER = re.compile(r"\bfuckin(?:g\b|'|\b)|\bthe fuck\b", _I)
# Turkish that already swears hard enough. Not "götür" (take), "boks" (boxing), "eksik" (missing), "sıçramak" (jump),
# "sıçan" (rat) or "yaramak" (be of use).
STRONG = re.compile(r"\b(?:has)?sik(?:[tei]\w*|\b)|\bamına\b|\bamk\b|\borospu\w*|\bbok(?!s)\w*|\bgöt(?!ür)\w*"
                    r"|\bpiç\w*|\bpuşt\w*|\bsıç(?!ra|an)\w*|\byara[kğ]\w*|\byarra\w*|\btaşa[kğ]\w*|\bkalta[kğ]\w*"
                    r"|\bsürtü[kğ]\w*|\byavşa[kğ]\w*|\bu?lan\b", _I)
# (English that must be there, softened Turkish, swearing of the same strength). In this order: "Lanet olsun" is
# "siktir" before a lone "lanet" becomes "sikik".
RULES = [
    (re.compile(r"\bfuck\s+you\b", _I), re.compile(r"\b[Cc]anın cehenneme\b"), "siktir git"),
    (re.compile(r"\bget the fuck out", _I), re.compile(r"\b[Dd]efol(?: git)?\b"), "siktir git"),
    (re.compile(r"\bshut the fuck up\b", _I), re.compile(r"\b[Kk]apa (?:lanet )?çeneni\b"), "kapa çeneni lan"),
    (re.compile(r"\bmotherf", _I), re.compile(r"\b[Aa]şağılık(?: herif)?"), "orospu çocuğu"),
    (re.compile(r"\bpiece of shit\b", _I), re.compile(r"\b[Pp]islik\b"), "bok parçası"),
    (re.compile(r"\bdon'?t give a (?:fuck|shit)\b", _I), re.compile(r"\b[Uu]murumda değil\b"), "sikimde değil"),
    (SWEARS, re.compile(r"\b[Kk]ahretsin\b|\b[Ll]anet olsun\b"), "siktir"),
    (re.compile(r"\bfuckin(?:g\b|'|\b)", _I), re.compile(r"\b[Ll]anet olası\b|\b[Ll]anet\b"), "sikik"),
]
_END = re.compile(r"[.!?…]+[\"'”’)]*$")
_LEAD = re.compile(r"^[\s\-–—\"'“‘(]+")


def _cased(repl: str, matched: str) -> str:
    return repl[:1].upper() + repl[1:] if matched[:1].isupper() else repl


def _ending(text: str) -> str:
    m = _END.search(text.strip())
    return m.group() if m else ""


def ready(en: str) -> str | None:
    """The hand-made translation of a common swearing sentence, with the English sentence's opening dash and end
    punctuation ("- Fuck you!" -> "- Siktir git!")."""
    tr = READY.get(M.text_key(en))
    if tr is None:
        return None
    lead = _LEAD.match(en)
    return (lead.group() if lead else "") + tr + _ending(en)


def fix_sentence(en: str, tr: str) -> str:
    """One English sentence and its translation."""
    if not tr:
        return tr
    if (r := ready(en)) is not None:
        return r
    if not SWEARS.search(en):
        return tr
    for need, soft, strong in RULES:
        if need.search(en):
            tr = soft.sub(lambda m: _cased(strong, m.group()), tr)
    if INTENSIFIER.search(en) and not STRONG.search(tr):
        end = _ending(tr)
        body = tr.strip()[:len(tr.strip()) - len(end)] if end else tr.strip()
        tr = f"{body} lan{end}"
    return tr


def fix(en: str, tr: str) -> str:
    """A whole subtitle and its translation (Google's, which is not sentence by sentence). With as many sentences on
    both sides each is fixed against its own; otherwise only the softened words are replaced. A translation with
    nothing to fix comes back exactly as it was."""
    if not tr:
        return tr
    ens, trs = M.split_sentences(en), M.split_sentences(tr)
    if ens and len(ens) == len(trs):
        fixed = [fix_sentence(e, t) for e, t in zip(ens, trs)]
        return " ".join(fixed) if fixed != trs else tr
    if not SWEARS.search(en):
        return tr
    for need, soft, strong in RULES:
        if need.search(en):
            tr = soft.sub(lambda m: _cased(strong, m.group()), tr)
    return tr
