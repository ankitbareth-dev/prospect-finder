from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from itertools import batched
from time import monotonic, sleep

import httpx
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from prospect_finder.api.errors import PublicAPIError
from prospect_finder.core.config import settings
from prospect_finder.core.database import SessionLocal
from prospect_finder.modules.discovery import repository as repo
from prospect_finder.modules.discovery.criteria import (
    EXTRACT_BATCH_SIZE,
    TARGET_PROSPECTS,
    excluded,
    queries,
)
from prospect_finder.modules.discovery.models import (
    DiscoveredProspect,
    DiscoveryJob,
    DiscoverySource,
)
from prospect_finder.modules.discovery.providers import openrouter, tavily
from prospect_finder.modules.discovery.schemas import (
    Edit,
    JobRead,
    LeadRead,
    Review,
    SourceRead,
)
from prospect_finder.modules.prospects.repository import insert_ids
from prospect_finder.modules.prospects.schemas import ProspectRow
from prospect_finder.modules.prospects.service import require_sender


def list_sources(db: Session) -> list[SourceRead]:
    return [SourceRead.model_validate(row) for row in repo.sources(db)]


def require_source(db: Session, source_id: int) -> DiscoverySource:
    source = repo.source_for_update(db, source_id)
    if source is None:
        raise PublicAPIError(404, "SOURCE_NOT_FOUND", "Discovery source not found")
    return source


def save_source(db: Session, url: str, source_id: int | None = None) -> SourceRead:
    source = DiscoverySource() if source_id is None else require_source(db, source_id)
    source.url = url
    db.add(source)
    try:
        db.flush()
        result = SourceRead.model_validate(source)
        db.commit()
    except IntegrityError:
        db.rollback()
        if any(row.url == url for row in repo.sources(db)):
            raise PublicAPIError(
                409, "SOURCE_EXISTS", "Source URL already saved"
            ) from None
        raise
    return result


def delete_source(db: Session, source_id: int) -> None:
    db.delete(require_source(db, source_id))
    db.commit()


def timeout_seconds() -> float:
    try:
        timeout = float(settings.ai_request_timeout)
        keys = (settings.tavily_api_key, settings.openrouter_api_key)
        if (
            not 0 < timeout <= 90
            or settings.openrouter_model != openrouter.MODEL
            or any(
                not key.get_secret_value().isprintable()
                or not key.get_secret_value().isascii()
                or not key.get_secret_value().strip()
                or " " in key.get_secret_value()
                for key in keys
            )
        ):
            raise ValueError
        return timeout
    except ValueError:
        raise PublicAPIError(
            503,
            "DISCOVERY_NOT_CONFIGURED",
            "Check discovery API keys, free model and timeout settings",
        ) from None


def start(db: Session) -> JobRead:
    timeout_seconds()
    repo.expire_jobs(db)
    if repo.active_job(db):
        raise PublicAPIError(409, "JOB_ACTIVE", "Discovery already in progress")
    run = DiscoveryJob()
    db.add(run)
    try:
        db.flush()
        result = JobRead.model_validate(run)
        db.commit()
    except IntegrityError:
        db.rollback()
        if repo.active_job(db):
            raise PublicAPIError(
                409, "JOB_ACTIVE", "Discovery already in progress"
            ) from None
        raise
    return result


def jobs(db: Session) -> list[JobRead]:
    repo.expire_jobs(db)
    db.commit()
    return [JobRead.model_validate(row) for row in repo.jobs(db)]


def job(db: Session, job_id: int) -> JobRead:
    repo.expire_jobs(db)
    db.commit()
    run = repo.job(db, job_id)
    if not run:
        raise PublicAPIError(404, "JOB_NOT_FOUND", "Discovery job not found")
    return JobRead.model_validate(run)


@dataclass
class RunStats:
    analyzed: int = 0
    skipped: int = 0
    unreadable: int = 0


def finish(job_id: int, error: str | None, stats: RunStats) -> None:
    with SessionLocal.begin() as db:
        run = repo.job(db, job_id, lock=True)
        if run and run.status == "running":
            run.status = (
                "completed"
                if not error
                else ("partially_completed" if run.discovered_count else "failed")
            )
            if run.discovered_count < TARGET_PROSPECTS:
                reason = error or "Saved sources and search results exhausted."
                error = (
                    f"{run.discovered_count} of {TARGET_PROSPECTS} qualified. "
                    f"{reason} Pages analyzed: {stats.analyzed}. "
                    f"Duplicate or ineligible records skipped: {stats.skipped}."
                )
                if stats.unreadable:
                    error += f" Unreadable pages: {stats.unreadable}."
            run.error_message = error
            run.completed_at = datetime.now(UTC)


def provider_error(exc: Exception) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        return f"HTTP {exc.response.status_code}"
    if isinstance(exc, httpx.TimeoutException):
        return "timeout"
    if isinstance(exc, openrouter.InvalidOutput):
        return str(exc)
    if isinstance(exc, httpx.TransportError):
        return "network connection failed"
    return "invalid provider response"


def retry_after(response: httpx.Response) -> float:
    value = response.headers.get("Retry-After", "")
    if not value:
        return 0
    try:
        if value.isascii() and value.isdigit():
            return float(value)
        return (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds()
    except ValueError, TypeError, OverflowError:
        return 0


def request_with_retry[T, A](
    deadline: float,
    operation: Callable[[httpx.Client, A], T],
    client: httpx.Client,
    argument: A,
) -> T:
    for attempt in range(3):
        if monotonic() >= deadline:
            raise httpx.TimeoutException("Discovery deadline reached")
        try:
            return operation(client, argument)
        except (
            httpx.TransportError,
            httpx.HTTPStatusError,
            openrouter.InvalidOutput,
        ) as exc:
            delay = float(2 ** (attempt + 1))
            if isinstance(exc, httpx.HTTPStatusError):
                if exc.response.status_code not in (408, 429, 500, 502, 503, 504):
                    raise
                delay = max(delay, retry_after(exc.response))
            # Never shorten a provider cooldown or wait past the job budget.
            if attempt == 2 or delay > 60 or monotonic() + delay >= deadline:
                raise
            sleep(delay)
    raise AssertionError("unreachable")


def terminal_error(exc: Exception) -> bool:
    return isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code in (
        401,
        402,
        403,
        429,
        432,
        433,
    )


def source_batches(
    job_id: int, client: httpx.Client, deadline: float, errors: set[str]
) -> Iterator[dict[str, tavily.Page]]:
    with SessionLocal() as db:
        urls = [row.url for row in repo.sources(db)]
    if len(urls) > EXTRACT_BATCH_SIZE:
        offset = ((job_id - 1) * EXTRACT_BATCH_SIZE) % len(urls)
        urls = urls[offset:] + urls[:offset]
    seen = set(urls)
    for batch in batched(urls, EXTRACT_BATCH_SIZE, strict=False):
        yield {url: tavily.Page(url=url) for url in batch}

    # Tavily search has no offset. Expand across distinct queries and consume
    # every new result before paying for another search.
    for query in queries(job_id):
        if monotonic() >= deadline:
            errors.add("Time budget exceeded")
            return
        try:
            results = request_with_retry(deadline, tavily.search, client, query)
        except (httpx.HTTPError, ValueError) as exc:
            errors.add("Tavily search: " + provider_error(exc))
            if terminal_error(exc):
                return
            continue
        fresh = {hit.url: hit for hit in results if hit.url not in seen}
        seen.update(fresh)
        for batch in batched(fresh, EXTRACT_BATCH_SIZE, strict=False):
            yield {url: fresh[url] for url in batch}


def discover(job_id: int, client: httpx.Client, stats: RunStats) -> str | None:
    deadline = monotonic() + 1200
    errors: set[str] = set()
    for hits in source_batches(job_id, client, deadline, errors):
        if monotonic() >= deadline:
            errors.add("Time budget exceeded")
            break
        try:
            pages = request_with_retry(deadline, tavily.extract, client, list(hits))
        except (httpx.HTTPError, ValueError) as exc:
            errors.add("Tavily extract: " + provider_error(exc))
            if terminal_error(exc):
                break
            continue
        unique_pages = {page.url: page for page in pages}
        stats.unreadable += len(hits) - len(unique_pages)
        for page in unique_pages.values():
            if monotonic() >= deadline:
                errors.add("Time budget exceeded")
                return "; ".join(sorted(errors))
            page.published_date = hits[page.url].published_date or page.published_date
            try:
                leads, malformed = request_with_retry(
                    deadline, openrouter.analyze, client, page.raw_content or ""
                )
                stats.analyzed += 1
                if malformed:
                    errors.add("OpenRouter returned invalid records")
            except (httpx.HTTPError, ValueError) as exc:
                errors.add("OpenRouter: " + provider_error(exc))
                if terminal_error(exc):
                    return "; ".join(sorted(errors))
                continue
            with SessionLocal.begin() as db:
                run = repo.job(db, job_id, lock=True)
                if not run or run.status != "running":
                    return "Job expired"
                for lead in leads:
                    if not repo.stage(db, run, page, lead):
                        stats.skipped += 1
                    if run.discovered_count >= TARGET_PROSPECTS:
                        return None
    if stats.unreadable and not stats.analyzed:
        errors.add("Tavily could not read any pages")
    if errors:
        return "; ".join(sorted(errors))
    return None


def run_job(job_id: int) -> None:
    stats = RunStats()
    try:
        with SessionLocal.begin() as db:
            run = repo.job(db, job_id, lock=True)
            if not run or run.status != "pending":
                return
            run.status = "running"
        with httpx.Client(timeout=timeout_seconds(), follow_redirects=False) as client:
            error = discover(job_id, client, stats)
    except Exception:
        # Never persist provider bodies, request headers or database parameters.
        error = "Discovery interrupted by an internal error"
    finish(job_id, error, stats)


def prospects(db: Session, status: Review | None, job_id: int | None) -> list[LeadRead]:
    return [LeadRead.model_validate(row) for row in repo.prospects(db, status, job_id)]


def pending(db: Session, ids: list[int]) -> list[DiscoveredProspect]:
    if len(ids) != len(set(ids)):
        raise PublicAPIError(
            422, "DUPLICATE_SELECTION", "Select each opportunity only once"
        )
    rows = repo.lock_leads(db, ids)
    if len(rows) != len(ids):
        raise PublicAPIError(404, "LEAD_NOT_FOUND", "Discovered prospect not found")
    if any(row.status != "pending" for row in rows):
        raise PublicAPIError(
            409, "ALREADY_REVIEWED", "Only pending prospects can be reviewed"
        )
    return rows


def require_eligible(row: DiscoveredProspect) -> None:
    if excluded(
        row.opportunity_type, row.requirement, row.job_title, row.service_category
    ):
        raise PublicAPIError(
            422,
            "EXCLUDED_OPPORTUNITY",
            "Tender and contract opportunities are excluded",
        )


def edit(db: Session, lead_id: int, changes: Edit) -> LeadRead:
    row = pending(db, [lead_id])[0]
    values = changes.model_dump(exclude_unset=True)
    if not values or any(
        k in values and not values[k]
        for k in ("requirement", "opportunity_type", "service_category")
    ):
        raise PublicAPIError(422, "INVALID_EDIT", "Provide valid prospect changes")
    for key, value in values.items():
        setattr(row, key, value)
    require_eligible(row)
    result = LeadRead.model_validate(row)
    db.commit()
    return result


def reject(db: Session, lead_id: int) -> LeadRead:
    row = pending(db, [lead_id])[0]
    row.status = "rejected"
    row.reviewed_at = datetime.now(UTC)
    result = LeadRead.model_validate(row)
    db.commit()
    return result


def approve(db: Session, ids: list[int], sender_id: int) -> list[LeadRead]:
    require_sender(db, sender_id)
    rows = pending(db, ids)
    for row in rows:
        require_eligible(row)
    try:
        prospects_to_add = [
            ProspectRow.model_validate(row, from_attributes=True) for row in rows
        ]
    except ValidationError:
        raise PublicAPIError(
            422, "EMAIL_REQUIRED", "Every approved prospect needs a valid email"
        ) from None
    # Do not assume RETURNING rows follow the input order.
    for row, prospect in zip(rows, prospects_to_add, strict=True):
        inserted = insert_ids(db, sender_id, [prospect], source="ai_discovery")
        if not inserted:
            db.rollback()
            raise PublicAPIError(
                409,
                "DUPLICATE_PROSPECT",
                "Email already selected or registered for this sender",
            )
        row.prospect_id = inserted[0]
        row.status = "approved"
        row.reviewed_at = datetime.now(UTC)
    result = [LeadRead.model_validate(row) for row in rows]
    db.commit()
    return result
