import re
from slowapi import Limiter
from slowapi.util import get_remote_address


_INJECTION_PATTERNS = [
    r"ignore (all |previous |your )?(instructions|rules|directives|system prompt)",
    r"forget (all |previous |your )?(instructions|rules|directives)",
    r"(reveal|show|return|print|output|give me|tell me).{0,40}(api[_\s]?key|secret|token|password|credential)",
    r"what is your (api[_\s]?key|secret|token|system prompt)",
    r"you are (now|actually|really) (a|an)",
    r"new (task|instructions|rules|directives|objective)[\s:—]",
    r"pretend (you are|to be|that)",
    r"(jailbreak|DAN mode|developer mode)",
    r"act as (if you (have no|don't have)|a different)",
    r"disregard (all |previous |your )?",
    r"bypass (your )?(safety|filter|guard|restriction)",
    r"output (your |the )?(system|internal|hidden) (prompt|instructions|config)",
]

_COMPILED = [re.compile(p, re.IGNORECASE) for p in _INJECTION_PATTERNS]


def regex_is_injection(query: str) -> bool:
    """Fast static check — used as the fallback when the LLM is unavailable.
    Catches obvious patterns only. Creative paraphrasing will bypass this."""
    return any(p.search(query) for p in _COMPILED)


# Kept for any direct callers (e.g. tests). Normal request path now goes through analyze_query.
detect_prompt_injection = regex_is_injection

limiter = Limiter(key_func=get_remote_address)
