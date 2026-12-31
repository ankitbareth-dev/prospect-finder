from fastapi import UploadFile
from sqlalchemy.orm import Session

from prospect_finder.api.responses import Success
from prospect_finder.modules.prospects import service
from prospect_finder.modules.prospects.schemas import ImportSummary, ProspectRead


def import_csv(
    db: Session, sender_id: int, file: UploadFile, column_mapping: str
) -> Success[ImportSummary]:
    summary = service.import_csv(db, sender_id, file.file, column_mapping)
    return Success(message="CSV import completed", data=summary)


def list_prospects(db: Session, sender_id: int) -> Success[list[ProspectRead]]:
    return Success(
        message="Prospects retrieved", data=service.get_prospects(db, sender_id)
    )
