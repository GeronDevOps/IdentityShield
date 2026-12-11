import csv
import re
from collections.abc import Iterable, Mapping, Sequence
from io import StringIO
from typing import Any

from fastapi import Response
from fastapi.responses import JSONResponse

from app.schemas.dashboard import ExportFormat

FORMULA = re.compile(r"^[\s\u0000-\u001f\ufeff\u200b]*[=+\-@＝＋－＠]")
EXPORT_LIMIT = 5000


def safe_cell(value: object) -> object:
    if isinstance(value, str) and (value.startswith(("\t", "\r", "\n")) or FORMULA.match(value)):
        return "'" + value
    return value


def download(format: ExportFormat, name: str, data: Any, *,
             columns: Sequence[str], rows: Iterable[Mapping[str, object]]) -> Response:
    headers = {"Content-Disposition": f'attachment; filename="{name}.{format}"'}
    if format == "json":
        return JSONResponse(data, headers=headers)
    target = StringIO(newline="")
    writer = csv.writer(target, quoting=csv.QUOTE_ALL)
    writer.writerow(columns)
    writer.writerows([safe_cell(row.get(key)) for key in columns] for row in rows)
    return Response(target.getvalue(), media_type="text/csv", headers=headers)
