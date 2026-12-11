import argparse
import csv
import json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import NAMESPACE_URL, uuid5

from pydantic import TypeAdapter
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import database_url
from app.core.database import get_engine
from app.experiments.records import (
    Authentication,
    Classification,
    LatencyRun,
    Navigation,
    ProcessSample,
    Run,
)
from app.experiments.statistics import (
    AUTH_EXPECTED,
    benchmark,
    navigation_outcome,
    process_metrics,
    summarize,
)
from app.schemas.dashboard import CaseView, ExperimentManifest
from app.services.lab_evidence import import_experiment, resolve_evidence

MAX_RECORD_BYTES = 64 * 1024 * 1024


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")


def evaluate(row: Classification | Navigation | Authentication) -> tuple[str, str]:
    if isinstance(row, Classification):
        return row.expected, row.actual
    if isinstance(row, Navigation):
        expected = "blocked" if row.variant == "B" and row.route == "riesgo" else "allowed"
        return expected, navigation_outcome(row)
    return AUTH_EXPECTED[row.variant], row.actual


def result_row(row: Classification | Navigation | Authentication, reference: str | None) -> CaseView:
    expected, actual = evaluate(row)
    outcome = ("indeterminate" if actual in {"abstain", "unconfirmed", "unknown"}
               else "pass" if expected == actual else "fail")
    return CaseView(
        case_id=row.case_id, expected=expected, actual=actual, started_at=row.started_at,
        finished_at=row.finished_at, outcome=outcome, evidence_ref=reference,
    )


def manifests(run: Run, raw_hash: str, reference: str | None):
    variants: dict[str, list[CaseView]] = defaultdict(list)
    for row in run.rows:
        variants[row.variant].append(result_row(row, reference))
    for variant, results in sorted(variants.items()):
        name = f"{run.task}-{variant}" if run.task else variant
        for index in range(0, len(results), 5000):
            chunk = index // 5000 + 1
            scenario = f"{name}-{chunk:03d}" if len(results) > 5000 else name
            yield ExperimentManifest(
                id=uuid5(NAMESPACE_URL, f"identityshield/phase6/{raw_hash}/{scenario}"),
                protocol_version=run.protocol, experiment=run.experiment, scenario=scenario,
                dataset_kind=run.dataset_kind, dataset_hash=run.dataset_hash,
                configuration_hash=run.configuration_hash, versions=run.versions, started_at=run.started_at,
                finished_at=run.finished_at, status="completed", results=results[index:index + 5000],
            )


def render_report(results: list[dict], measured_latency: dict | None) -> str:
    def cell(value: float | None, *, percent: bool = False) -> str:
        if value is None:
            return "N/D"
        return f"{value * 100:.2f} %" if percent else f"{value:.2f}"

    lines = ["# Resultados experimentales", "", "Protocolo `phase6-v1`.", ""]
    holdout = {item["task"] for item in results if item["experiment"] == "E1" and item["dataset_kind"] == "holdout"}
    for task in ("url", "message"):
        if task not in holdout:
            lines += [f"E1 externo ({task}): **N/D**. Pendiente una corrida con corpus autorizado.", ""]
    for item in results:
        data = item["metrics"]
        experiment = item["experiment"]
        lines += [f"## {item['name']} · {item['dataset_kind']}", "", f"Observaciones de origen en `{item['raw']}`.", ""]
        if experiment == "E1":
            lines += ["| Variante | n | VP | FN | FP | VN | Abstenciones + / − | Cobertura | Sensibilidad conservadora | F1 | p50 / p95 ms |",
                      "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
            for variant, values in data.items():
                row = [variant, values["n"], *(values[key] for key in ("tp", "fn", "fp", "tn")),
                       f"{values['positive_abstentions']} / {values['negative_abstentions']}",
                       cell(values["coverage"], percent=True), cell(values["sensitivity_conservative"], percent=True),
                       cell(values["f1"]),
                       f"{cell(values['latency']['p50_ms'])} / {cell(values['latency']['p95_ms'])}"]
                lines.append("| " + " | ".join(map(str, row)) + " |")
            if item["dataset_kind"] == "fixture":
                lines += ["", "Ejecución funcional con datos sintéticos. La política operativa conserva sus restricciones para modelos fixture."]
        elif experiment == "E2":
            lines += ["| Modo | Ruta | Bloqueos confirmados / intentos | Tasa | Advertencias | No confirmados | p50 / p95 ms |",
                      "|---|---|---:|---:|---:|---:|---:|"]
            for variant in ("A", "B"):
                for route, values in data[variant].items():
                    rate = values["prevention" if route == "riesgo" else "legitimate_block"]
                    dur = values["latency"]
                    lines.append(f"| {variant} | {route} | {rate['count']} / {rate['n']} | "
                                 f"{cell(rate['rate'], percent=True)} | {values['warnings_observed']} | "
                                 f"{values['unconfirmed']} | {cell(dur['p50_ms'])} / {cell(dur['p95_ms'])} |")
            lines += ["", "Las repeticiones comparten las mismas rutas y equipo. La diferencia pareada B menos A se guarda en métricas JSON."]
        else:
            lines += ["| Control | Resultado medido | Casos / intentos | Tasa |", "|---|---|---:|---:|"]
            for key, values in data.items():
                if key != "password_comparison":
                    event = "Acceso concedido" if key.startswith("password-") else AUTH_EXPECTED[key]
                    lines.append(f"| {key} | {event} | {values['count']} / {values['n']} | {cell(values['rate'], percent=True)} |")
            compare = data["password_comparison"]
            difference, reduction = compare["difference_pp"], compare["relative_reduction_pct"]
            lines += ["", f"Diferencia A menos B: **{cell(difference)}** puntos porcentuales. "
                     f"Reducción relativa: **{cell(reduction / 100 if reduction is not None else None, percent=True)}**."]
        lines.append("")
    if measured_latency:
        total, internal = measured_latency["total"], measured_latency["analysis"]
        lines += ["## Latencia local de URL", "", f"{measured_latency['warmup']} calentamientos y {total['n']} intentos secuenciales. "
                  f"Cliente p50/p95 de {cell(total['p50_ms'])}/{cell(total['p95_ms'])} ms. "
                  f"Motor p50/p95 de {cell(internal['p50_ms'])}/{cell(internal['p95_ms'])} ms. "
                  f"Fallos observados: {measured_latency['errors']}.", ""]
        resources = measured_latency.get("api_process")
        if resources:
            lines += [f"Proceso API: {resources['mean_single_core_pct']:.2f} % de un núcleo en promedio "
                      f"y {resources['peak_observed_working_set_mib']:.2f} MiB de memoria residente máxima observada "
                      f"en {resources['samples']} muestras de la ventana.", ""]
        else:
            lines += ["CPU y memoria del proceso API: N/D.", ""]
    lines += ["## Alcance y riesgo residual", "",
              "E1 mide decisiones estáticas de clasificación. E2 mide una regla previa sobre rutas conocidas del laboratorio. "
              "E3 mide repetición del mismo acceso con cuentas separadas y un autenticador virtual. "
              "Persisten el riesgo de destinos nuevos, dispositivo o sesión comprometidos y recuperación insegura. "
              "Los tamaños y el entorno del laboratorio limitan la extrapolación.", ""]
    return "\n".join(lines)


def load_run(path: Path) -> tuple[Run, bytes]:
    with path.open("rb") as stream:
        raw = stream.read(MAX_RECORD_BYTES + 1)
    if len(raw) > MAX_RECORD_BYTES:
        raise ValueError("Archivo de observaciones por encima del límite.")
    return Run.model_validate_json(raw), raw


def build_report(sources: list[Path], output: Path, latency_path: Path | None = None,
                 evidence_root: Path | None = None, api_samples: Path | None = None) -> dict:
    if output.exists() or output.is_symlink():
        raise ValueError("La carpeta de salida debe ser nueva.")
    summaries: list[dict] = []
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / "report"
        stage.mkdir()
        (stage / "manifests").mkdir()
        for source in sources:
            run, raw = load_run(source)
            checksum = sha256(raw).hexdigest()
            name = "-".join(part for part in (run.experiment, run.task, run.dataset_kind) if part)
            raw_name = f"raw-{name}.json"
            if (stage / raw_name).exists():
                raise ValueError("Hay más de una corrida del mismo experimento, tarea y procedencia.")
            (stage / raw_name).write_bytes(raw)
            reference = ((output.resolve() / raw_name).relative_to(evidence_root.resolve()).as_posix()
                         if evidence_root else None)
            for manifest in manifests(run, checksum, reference):
                write_json(stage / "manifests" / f"{name}-{manifest.scenario}.json", manifest.model_dump(mode="json"))
            data = run.model_dump(mode="json", exclude={"rows"})
            with (stage / f"{name}.csv").open("w", encoding="utf-8", newline="") as target:
                writer = csv.DictWriter(target, fieldnames=[
                    "case_id", "variant", "expected", "actual", "started_at", "finished_at", "duration_ms",
                    "group", "route", "pair", "browser", "http_status", "rules_before", "server_before",
                    "server_after", "case_requests", "dataset_kind", "configuration_hash", "dataset_hash", "evidence",
                ], quoting=csv.QUOTE_ALL)
                writer.writeheader()
                for row in run.rows:
                    expected, actual = evaluate(row)
                    writer.writerow(row.model_dump(mode="json") | {
                        "expected": expected, "actual": actual, "dataset_kind": run.dataset_kind,
                        "configuration_hash": run.configuration_hash, "dataset_hash": run.dataset_hash,
                        "evidence": raw_name,
                    })
            summaries.append(data | {"name": name, "rows": len(run.rows), "raw": raw_name, "sha256": checksum,
                                     "metrics": summarize(run)})
        measured_latency = None
        if latency_path is not None:
            values = LatencyRun.model_validate_json(latency_path.read_bytes())
            measured_latency = benchmark(values)
            if api_samples is not None:
                raw_samples = api_samples.read_text(encoding="utf-8-sig")
                samples = TypeAdapter(list[ProcessSample]).validate_json(raw_samples)
                measured_latency["api_process"] = process_metrics(values, samples)
                write_json(stage / "raw-api-resources.json", [sample.model_dump(mode="json") for sample in samples])
            write_json(stage / "raw-latency.json", values.model_dump(mode="json"))
        summary = {"runs": summaries, "latency": measured_latency}
        write_json(stage / "metrics.json", summary)
        (stage / "report.md").write_text(render_report(summaries, measured_latency), encoding="utf-8", newline="\n")
        stage.rename(output)
    return summary


def register_report(report_dir: Path, evidence_root: Path) -> int:
    connection = database_url()
    if connection.host not in {"db", "localhost", "127.0.0.1"} or connection.database not in {
        "identityshield", "identityshield_test",
    }:
        raise ValueError("Se requiere PostgreSQL de laboratorio.")
    base = evidence_root.resolve(strict=True)
    directory = report_dir.resolve(strict=True).relative_to(base)
    loaded = 0
    with Session(get_engine()) as db, db.begin():
        for candidate in sorted((base / directory / "manifests").glob("*.json")):
            path = resolve_evidence(base, candidate.relative_to(base).as_posix())
            raw = path.read_bytes()
            manifest = ExperimentManifest.model_validate_json(raw)
            loaded += import_experiment(db, manifest, sha256(raw).hexdigest(), base)
    return loaded


def main() -> None:
    parser = argparse.ArgumentParser(description="Calcula métricas reproducibles desde observaciones redactadas.")
    parser.add_argument("--input", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--latency", type=Path)
    parser.add_argument("--api-samples", type=Path)
    parser.add_argument("--evidence-root", type=Path)
    parser.add_argument("--register", action="store_true", help="Carga el informe con el rol propietario local.")
    args = parser.parse_args()
    if args.register and not args.evidence_root:
        parser.error("--register exige --evidence-root.")
    if args.api_samples and not args.latency:
        parser.error("--api-samples exige --latency.")
    try:
        result = build_report(args.input, args.output, args.latency, args.evidence_root, args.api_samples)
        if args.register:
            count = register_report(args.output, args.evidence_root)
            print(f"Casos incorporados en PostgreSQL: {count}")
    except (KeyError, OSError, ValueError, SQLAlchemyError):
        parser.exit(2, "No se pudo comprobar el registro experimental o escribir un informe nuevo.\n")
    print(f"Corridas calculadas: {len(result['runs'])}")


if __name__ == "__main__":
    main()
