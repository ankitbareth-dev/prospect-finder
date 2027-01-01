import re
import unicodedata

AI_SEARCHES = {
    "agentic AI development": '"agentic AI" OR "agentic workflows"',
    "AI agents and multi-agent systems": '"AI agents" OR "multi-agent systems"',
    "AI/ML software development": '"AI developer" OR "AI/ML engineer"',
    "generative AI applications": '"generative AI" OR "GenAI applications"',
    "LLM integration and development": '"LLM integration" OR "LLM developer"',
    "AI-powered business automation": '"AI automation" OR "AI workflow automation"',
    "AI chatbots and virtual assistants": (
        '"AI chatbot" OR "virtual assistant developer"'
    ),
    "AI integration into existing software": '"integrate AI" OR "AI integration"',
    "RAG-based applications": '"RAG developer" OR "retrieval augmented generation"',
    "machine learning and predictive analytics": (
        '"machine learning" OR "predictive analytics"'
    ),
}
AI_SERVICES = tuple(AI_SEARCHES)
TRADITIONAL_SERVICES = (
    "website development",
    "web application development",
    "mobile application development",
    "custom software development",
    "e-commerce development",
    "Shopify development",
    "WordPress development",
    "SEO services",
    "website redesign",
    "website maintenance",
    "frontend development",
    "backend development",
    "full-stack development",
    "software developers",
    "development agencies",
)
SERVICES = AI_SERVICES + TRADITIONAL_SERVICES
SOURCES = (
    "ycombinator.com",
    "linkedin.com",
    "wellfound.com",
    "news.ycombinator.com",
    "reddit.com",
    "producthunt.com",
)
TARGET_PROSPECTS = 100
EXTRACT_BATCH_SIZE = 5
SEARCH_RESULTS = 20
ALLOWED_TYPES = ("job_posting", "service_requirement", "other")

_DEMAND = re.compile(
    r"\b(?:we|i|our (?:company|team|business))\s+(?:are |am )?"
    r"(?:need|want|seek|require|plan to|looking (?:for|to)|hiring)\b|"
    r"\b(?:hiring|recruiting|seeks?|seeking|looking (?:for|to)|needs?|requires?|"
    r"wanted|needed|vacancy|join our team|job opening|recommendations? for|"
    r"in search of|planning to|can anyone recommend)\b",
    re.I,
)
_SALES_PITCH = re.compile(
    r"\b(?:are you looking for|do you need|your (?:business )?needs|"
    r"(?:seeking|looking for) (?:new )?(?:clients|customers|projects|work)|"
    r"(?:we|i) (?:offer|provide|sell|specialize in|build|deliver)|"
    r"hire (?:us|me)|contact us|book a demo)\b",
    re.I,
)


def has_demand(requirement: str) -> bool:
    # Remove common sales phrases before testing for a separate buyer request.
    if _SALES_PITCH.search(requirement):
        requirement = re.sub(
            r"(?:^|[.!]\s+)(?:looking for|need)\b[^?!.]*\?",
            " ",
            requirement,
            flags=re.I,
        )
    return bool(_DEMAND.search(_SALES_PITCH.sub(" ", requirement)))


# Match each opportunity independently: a single page may contain many listings.
_EXCLUDED = re.compile(
    r"\b(?:tender(?:s|ing)?|(?:sub\s*)?contract(?:s|ing|ors?|ual)?|"
    r"freelanc(?:e|ers?|ing)|rfps?|rfqs?|ifts?|itbs?|ifbs?|"
    r"requests? for (?:proposals?|quotes?|quotations?|bids?)|"
    r"(?:invitation|call) (?:to|for) (?:bids?|tenders?)|"
    r"(?:submit|soliciting|inviting) (?:a |your )?bids?)\b"
)
_NON_OFFERS = re.compile(
    r"\b(?:(?:no|not|without|not hiring|not seeking|not looking for) "
    r"(?:a |any )?(?:contractors?|contracts?|freelancers?|tenders?|rfps?)|"
    r"smart contracts?|contract management|contract testing|"
    r"(?:general|building|construction|roofing) contractors? "
    r"(?:seeking|looking|needs?))\b"
)
_LABEL = re.compile(
    r"\b(?:tender|rfp|rfq|request for proposals?|invitation to bid|"
    r"contract(?:or|ual|[- ]to[- ]hire)?|freelance)"
    r"(?: (?:position|opportunity|role|notice))?[\s:|#*–—\-]+$",
    re.I,
)


def has_eligible_quote(text: str, requirement: str) -> bool:
    # A verbatim excerpt can omit the label immediately before the quote.
    positions = re.finditer(re.escape(requirement), text)
    return any(
        not _LABEL.search(text[max(0, match.start() - 80) : match.start()])
        for match in positions
    )


def excluded(
    opportunity_type: str,
    requirement: str,
    job_title: str | None,
    service_category: str,
) -> bool:
    if opportunity_type not in ALLOWED_TYPES:
        return True
    for field in (requirement, job_title or "", service_category):
        text = unicodedata.normalize("NFKC", field).casefold()
        words = re.sub(r"[\W_]+", " ", text)
        if _EXCLUDED.search(_NON_OFFERS.sub(" ", words)):
            return True
    return False


def queries(job_id: int) -> list[str]:
    # Keep the first searches focused on agents on every run.
    def terms(offset: int) -> str:
        return " OR ".join(
            TRADITIONAL_SERVICES[(job_id + offset + i) % len(TRADITIONAL_SERVICES)]
            for i in range(3)
        )

    platforms = list(SOURCES)
    if job_id % 2 == 0:
        platforms.reverse()
    demand = '("looking for" OR "we need" OR "seeking" OR "hiring")'
    primary = [f"{demand} ({keywords})" for keywords in AI_SEARCHES.values()]
    for index in range(0, len(platforms), 2):
        sites = f"(site:{platforms[index]} OR site:{platforms[index + 1]})"
        topic = AI_SERVICES[(job_id + index) % len(AI_SERVICES)]
        primary.append(f"{sites} {demand} ({AI_SEARCHES[topic]})")

    # Include secondary searches early enough to run even on busy sources.
    searches = [
        *primary[:4],
        f'{demand} ("custom software development" OR "web development")',
        *primary[4:8],
        f'{demand} ("mobile application development" OR "SEO services")',
        *primary[8:],
        *(
            f"{demand} ({terms(offset)})"
            for offset in range(0, len(TRADITIONAL_SERVICES), 3)
        ),
    ]
    return [
        query + " -tender -tenders -RFP -RFQ -contract -contractor -freelance"
        for query in searches
    ]
