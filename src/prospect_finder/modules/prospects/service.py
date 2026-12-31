import csv
import json
from io import TextIOWrapper
from typing import BinaryIO

from pydantic import ValidationError
from sqlalchemy.orm import Session

from prospect_finder.api.errors import PublicAPIError
from prospect_finder.modules.prospects import repository
from prospect_finder.modules.prospects.schemas import (
    ImportSummary,
    ProspectRead,
    ProspectRow,
)


def require_sender(db: Session, sender_id: int) -> None:
    if not repository.sender_exists(db, sender_id):
        raise PublicAPIError(404, "SENDER_NOT_FOUND", "Sender account not found")


def unique_columns(pairs: list[tuple[str, object]]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for column, field in pairs:
        column = column.strip()
        if (
            not column
            or column in mapping
            or not isinstance(field, str)
            or not field.strip()
        ):
            raise ValueError
        mapping[column] = field.strip()
    return mapping


def parse_mapping(raw: str) -> dict[str, str]:
    try:
        if not raw.lstrip().startswith("{"):
            raise ValueError
        mapping: dict[str, str] = json.loads(raw, object_pairs_hook=unique_columns)
        if len(set(mapping.values())) != len(mapping):
            raise ValueError
        fields = ProspectRow.model_fields.keys()
        if "email" in mapping.values() and set(mapping.values()) <= fields:
            return mapping
        if "email" in mapping and mapping.keys() <= fields:
            return {column: field for field, column in mapping.items()}
        raise ValueError
    except ValueError, RecursionError:
        raise PublicAPIError(
            422,
            "INVALID_MAPPING",
            "Map unique CSV headers to prospect fields, including email",
        ) from None


def read_rows(
    db: Session, sender_id: int, stream: TextIOWrapper, mapping: dict[str, str]
) -> ImportSummary:
    first = stream.readline()
    if not first.strip():
        raise PublicAPIError(422, "INVALID_CSV", "CSV header is required")
    stream.seek(0)
    try:
        delimiter = csv.Sniffer().sniff(first, delimiters=",;\t|").delimiter
    except csv.Error:
        delimiter = ","
    reader = csv.reader(stream, delimiter=delimiter, strict=True)
    headers = [name.strip() for name in next(reader)]
    if len(headers) != len(set(headers)) or "" in headers:
        raise PublicAPIError(
            422, "INVALID_CSV", "CSV headers must be unique and nonempty"
        )
    if not mapping.keys() <= set(headers):
        raise PublicAPIError(422, "MISSING_COLUMNS", "A mapped CSV column is missing")
    indexes = {field: headers.index(header) for header, field in mapping.items()}
    summary = ImportSummary()
    batch: list[ProspectRow] = []
    for cells in reader:
        if not cells:
            continue
        summary.total += 1
        if len(cells) > len(headers) or any("\x00" in cell for cell in cells):
            summary.invalid += 1
            continue
        values = {
            field: (cells[i].strip() or None) if i < len(cells) else None
            for field, i in indexes.items()
        }
        try:
            batch.append(ProspectRow.model_validate(values))
        except ValidationError:
            summary.invalid += 1
            continue
        if len(batch) == 500:
            summary.imported += repository.insert_new(db, sender_id, batch)
            batch.clear()
    if batch:
        summary.imported += repository.insert_new(db, sender_id, batch)
    summary.duplicate = summary.total - summary.imported - summary.invalid
    return summary


def import_csv(
    db: Session, sender_id: int, file: BinaryIO, column_mapping: str
) -> ImportSummary:
    require_sender(db, sender_id)
    mapping = parse_mapping(column_mapping)
    stream = TextIOWrapper(file, encoding="utf-8-sig", newline="")
    try:
        summary = read_rows(db, sender_id, stream, mapping)
    except csv.Error, UnicodeDecodeError:
        raise PublicAPIError(
            422, "INVALID_CSV", "Expected a well-formed UTF-8 CSV file"
        ) from None
    finally:
        stream.detach()
    db.commit()
    return summary


def get_prospects(db: Session, sender_id: int) -> list[ProspectRead]:
    require_sender(db, sender_id)
    return [
        ProspectRead.model_validate(row)
        for row in repository.list_prospects(db, sender_id)
    ]
