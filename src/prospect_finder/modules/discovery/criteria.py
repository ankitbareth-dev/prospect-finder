import re
import unicodedata

SERVICES = (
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
    # Rotate service/source pairings while keeping general web searches unrestricted.
    def terms(offset: int) -> str:
        return " OR ".join(
            SERVICES[(job_id + offset + i) % len(SERVICES)] for i in range(3)
        )

    platforms = list(SOURCES)
    if job_id % 2 == 0:
        platforms.reverse()
    searches = [
        f"(site:{platforms[0]} OR site:{platforms[1]}) hiring developers {terms(0)}",
        f"(site:{platforms[2]} OR site:{platforms[3]}) seeking developer {terms(3)}",
        f"(site:{platforms[4]} OR site:{platforms[5]}) looking for agency {terms(6)}",
        f"business seeking technology partner {terms(9)}",
        f"company hiring permanent employees {terms(12)}",
    ]
    searches.extend(
        f'("looking for" OR "seeking" OR "hiring") "{service}"' for service in SERVICES
    )
    return [
        query + " -tender -tenders -RFP -RFQ -contract -contractor -freelance"
        for query in searches
    ]
