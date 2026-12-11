import csv
from io import StringIO

import pytest

from app.services.exports import download


@pytest.mark.parametrize("cell", ["=1+1", "  +1", "-3", "@texto", "\ttexto", "\rtexto", " ＝1", "\ufeff=1"])
def test_csv_neutralizes_formula_cells(cell: str) -> None:
    response = download("csv", "fixed", [], columns=["value"], rows=[{"value": cell}, {"value": -3}])
    assert list(csv.reader(StringIO(response.body.decode()))) == [["value"], ["'" + cell], ["-3"]]
