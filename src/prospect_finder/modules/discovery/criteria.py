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
MAX_PAGES = 5


def queries(job_id: int) -> list[str]:
    # Rotate service/source pairings while keeping general web searches unrestricted.
    def terms(offset: int) -> str:
        return " OR ".join(
            SERVICES[(job_id + offset + i) % len(SERVICES)] for i in range(3)
        )

    platforms = list(SOURCES)
    if job_id % 2 == 0:
        platforms.reverse()
    return [
        f"(site:{platforms[0]} OR site:{platforms[1]}) hiring developers {terms(0)}",
        f"(site:{platforms[2]} OR site:{platforms[3]}) seeking developer {terms(3)}",
        f"(site:{platforms[4]} OR site:{platforms[5]}) looking for agency {terms(6)}",
        f"public RFP request for proposals {terms(9)}",
        f"company seeking contractor freelance project {terms(12)}",
    ]
