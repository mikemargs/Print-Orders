from datetime import UTC, date
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import Employee, EndOfDayReport, Location, utcnow
from ..schemas.end_of_day import DayTotals, EndOfDaySave
from ..web_sessions import get_web_db, web_auth_context, web_mutation_context

router = APIRouter(prefix='/api/end-of-day', tags=['end-of-day'])


def _store(db, auth, location_id):
    row = db.get(Location, location_id)
    if not row or row.company_id != auth.company_id:
        raise HTTPException(404, 'Store not found')
    return row


def _store_data(store):
    return {key: getattr(store, key) for key in ('id', 'name', 'store_number', 'timezone', 'active')}


def _query(auth, location_id, report_date):
    return select(EndOfDayReport).where(
        EndOfDayReport.company_id == auth.company_id,
        EndOfDayReport.location_id == location_id,
        EndOfDayReport.report_date == report_date,
    )


def _serialize(db, row, include_data=True):
    employee = db.get(Employee, row.updated_by)
    result = {
        'id': row.id, 'location_id': row.location_id, 'report_date': row.report_date.isoformat(),
        'version': row.version, 'store': _store_data(db.get(Location, row.location_id)),
        'created_by': row.created_by, 'updated_by': row.updated_by,
        'updated_by_name': employee.name if employee else '',
        'created_at': row.created_at.replace(tzinfo=row.created_at.tzinfo or UTC).isoformat(),
        'updated_at': row.updated_at.replace(tzinfo=row.updated_at.tzinfo or UTC).isoformat(),
    }
    if include_data:
        # Older reports have no Other row. Add blank cells to the response only.
        packages = {**row.data['packages']}
        packages.setdefault('other', DayTotals().model_dump(mode='json'))
        result['data'] = {**row.data, 'packages': packages}
    return result


def _conflict(db, auth, location_id, report_date):
    current = db.scalar(_query(auth, location_id, report_date).execution_options(populate_existing=True))
    return JSONResponse(status_code=409, content={
        'detail': 'This report changed on another device. Review the saved version before saving again.',
        'current': _serialize(db, current) if current else None,
    })


@router.get('')
def list_reports(
    location_id: str = '', date_from: date | None = None, date_to: date | None = None,
    limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
    auth=Depends(web_auth_context), db: Session = Depends(get_web_db),
):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(400, 'The start date must be on or before the end date')
    query = select(EndOfDayReport).where(EndOfDayReport.company_id == auth.company_id)
    if location_id:
        _store(db, auth, location_id)
        query = query.where(EndOfDayReport.location_id == location_id)
    if date_from:
        query = query.where(EndOfDayReport.report_date >= date_from)
    if date_to:
        query = query.where(EndOfDayReport.report_date <= date_to)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(EndOfDayReport.report_date.desc(), EndOfDayReport.location_id).offset(offset).limit(limit)).all()
    return {'reports': [_serialize(db, row, include_data=False) for row in rows], 'total': total}


@router.get('/{location_id}/{report_date}')
def get_report(location_id: str, report_date: date, auth=Depends(web_auth_context), db: Session = Depends(get_web_db)):
    store = _store(db, auth, location_id)
    row = db.scalar(_query(auth, location_id, report_date))
    return {'store': _store_data(store), 'report': _serialize(db, row) if row else None}


@router.put('/{location_id}/{report_date}')
def save_report(
    location_id: str, report_date: date, body: EndOfDaySave, response: Response,
    auth=Depends(web_mutation_context), db: Session = Depends(get_web_db),
):
    store = _store(db, auth, location_id)
    if not store.active:
        raise HTTPException(403, 'Reports for inactive stores are read only')
    if auth.role != 'admin' and auth.location_id != location_id:
        raise HTTPException(403, 'Switch to this store before saving its End of Day report')
    row = db.scalar(_query(auth, location_id, report_date))
    if (row and row.version != body.version) or (not row and body.version != 0):
        return _conflict(db, auth, location_id, report_date)
    data = body.data.model_dump(mode='json')
    if not row:
        row = EndOfDayReport(
            id=str(uuid4()), company_id=auth.company_id, location_id=location_id,
            report_date=report_date, data=data, version=1,
            created_by=auth.employee_id, updated_by=auth.employee_id,
        )
        db.add(row)
        try:
            db.commit()
        except IntegrityError:
            # A second creator may have saved this date since our initial read.
            db.rollback()
            if db.scalar(_query(auth, location_id, report_date)):
                return _conflict(db, auth, location_id, report_date)
            raise
        response.status_code = 201
    else:
        result = db.execute(update(EndOfDayReport).where(
            EndOfDayReport.id == row.id, EndOfDayReport.company_id == auth.company_id,
            EndOfDayReport.version == body.version,
        ).values(data=data, version=body.version + 1, updated_by=auth.employee_id, updated_at=utcnow()).execution_options(synchronize_session=False))
        if result.rowcount != 1:
            db.rollback()
            return _conflict(db, auth, location_id, report_date)
        db.commit()
        db.refresh(row)
    return _serialize(db, row)
