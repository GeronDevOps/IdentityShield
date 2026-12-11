import csv
import json
from hashlib import sha256
from pathlib import Path

TARGET = Path(__file__).resolve().parent
SOURCE = "identityshield-fixture"
SCENARIOS = {
    "url": {
        "legitimate": (
            "https://biblioteca.example/catalogo/{}", "https://archivo.example/documentos/{}",
            "https://agenda.example/horarios/{}", "https://museo.example/colecciones/{}",
            "https://taller.example/programa/{}", "https://parque.example/mapas/{}",
            "https://correo-ficticio.example/guias/{}", "https://colegio.example/cursos/{}",
        ),
        "phishing": (
            "http://fixture@cuenta-nube.example/login/{}", "http://aviso.cuenta-monte.example:8081/verificar/{}",
            "http://nubaluna-login.example:8081/account/{}", "https://clave-valle.example/password/{}",
            "http://cuenta-rio.example:8081/signin/{}", "https://verify.cuenta-faro.example/identidad/{}",
            "http://fixture@clave-bosque.example/login/{}", "https://auth.cuenta-isla.example/clave/{}",
        ),
    },
    "message": {
        "legitimate": (
            "La biblioteca publica su catálogo para el día {}.", "La reunión del taller figura en la agenda {}.",
            "El museo abre la colección de mapas en sala {}.", "Se publicó el cuaderno de ejercicios {}.",
            "El boletín del parque lista senderos en la página {}.", "El restaurante anuncia la carta del día {}.",
            "Las inscripciones al curso pasan al aula {}.", "La entrega de materiales corresponde al lote {}.",
        ),
        "phishing": (
            "Ingresa tu contraseña. La ficha de prueba indica un plazo de {} minutos.",
            "Comparte tu código de acceso. El caso {} representa un bloqueo de cuenta.",
            "El caso {} muestra un aviso urgente que solicita enviar una clave.",
            "Proporciona las credenciales ahora mismo. Es el caso sintético {}.",
            "Se pide una contraseña ante una suspensión en este caso de prueba {}.",
            "El aviso {} menciona cierre de cuenta y solicita credenciales.",
            "Envía tu código de acceso en {} horas según el caso de prueba.",
            "La simulación {} registra una solicitud de contraseña tras una amenaza de bloqueo.",
        ),
    },
}


def main() -> None:
    for task, scenarios in SCENARIOS.items():
        dataset = TARGET / f"{task}.csv"
        with dataset.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(("sample_id", "text", "label", "group_id", "source"))
            for label, templates in scenarios.items():
                for index, template in enumerate(templates, 1):
                    group = f"{task}-{label}-{index:02}"
                    for variant in (17, 23):
                        writer.writerow((f"{group}-{variant}", template.format(variant), label, group, SOURCE))
        manifest = {
            "task": task, "kind": "fixture", "version": "fixtures-1.0.0",
            "sha256": sha256(dataset.read_bytes()).hexdigest(),
            "sources": {SOURCE: {"reference": "repo:ml/datasets/fixtures/generate.py",
                                 "license": "Fixture original para pruebas de IdentityShield",
                                 "language": "es"}},
            "review_reference": "Plantillas ficticias versionadas en ml/datasets/fixtures/generate.py",
            "no_personal_data_reviewed": True,
            "limitations": "Corpus pequeño, balanceado y artificial. Solo verifica el funcionamiento del pipeline.",
        }
        with (TARGET / f"{task}.json").open("w", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
