from server import MAX_TRACKED_CASES, RISK_ROUTE, Counters, case_name, page


def test_case_ids_and_counter_bounds() -> None:
    assert case_name("case=r-0a1b2c3d-prueba") == "r-0a1b2c3d-prueba"
    assert case_name("case=manual-a") == "manual-a"
    for rejected in ("case=usuario", "case=manual-a&otro=dato", "case=manual-a&case=manual-b",
                     "case=manual-a%40example", "fragmento", "x" * 121):
        assert case_name(rejected) is None
    counters = Counters()
    counters.record(RISK_ROUTE, None)
    for index in range(MAX_TRACKED_CASES + 1):
        counters.record(RISK_ROUTE, f"r-0a1b2c3d-caso-{index}")
    snapshot = counters.snapshot()
    assert snapshot["totals"]["riesgo"] == MAX_TRACKED_CASES + 2
    assert len(snapshot["cases"]) == MAX_TRACKED_CASES
    assert not any(row["case"] == "r-0a1b2c3d-caso-0" for row in snapshot["cases"])


def test_neutral_pages_have_no_credential_fields() -> None:
    content = page("Ruta neutra de riesgo", "Página de prueba.")
    assert b"LABORATORIO" in content
    assert b"<form" not in content and b"<input" not in content and b"<script" not in content
