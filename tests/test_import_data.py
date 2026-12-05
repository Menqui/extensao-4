import json
from pathlib import Path

from sqlalchemy import func, select

from app.config import Settings
from app.db import make_session_factory
from app.models import DatasetVersao, Prova, Questao
from scripts.import_data import import_file, import_path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "data" / "questoes" / "exemplo.json"
REAL_2026 = ROOT / "data" / "questoes" / "inep_2026_regular.json"
REAL_2025 = ROOT / "data" / "questoes" / "inep_2025_regular.json"


def test_example_import_is_idempotent(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'seed.db'}",
        media_dir=ROOT / "data" / "imagens",
        dataset_version="seed-test",
    )
    first = import_file(EXAMPLE, settings=settings)
    second = import_file(EXAMPLE, settings=settings)
    factory = make_session_factory(settings.database_url)
    with factory() as session:
        total = session.scalar(select(func.count()).select_from(Questao))
        versions = session.scalar(select(func.count()).select_from(DatasetVersao))
    assert first == {"inseridas": 16, "atualizadas": 0, "ignoradas": 0, "erros": 0}
    assert second == {"inseridas": 0, "atualizadas": 16, "ignoradas": 0, "erros": 0}
    assert total == 16
    assert versions == 1


def test_invalid_answer_and_unknown_subject_are_reported(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'invalid.db'}",
        media_dir=ROOT / "data" / "imagens",
    )
    record = json.loads(EXAMPLE.read_text(encoding="utf-8"))[0]
    bad_key = dict(record, gabarito="Z")
    bad_subject = dict(record, numero_original=99, assunto_principal="assunto-inexistente")
    source = tmp_path / "invalid.json"
    source.write_text(json.dumps([bad_key, bad_subject]), encoding="utf-8")
    result = import_file(source, settings=settings)
    factory = make_session_factory(settings.database_url)
    with factory() as session:
        total = session.scalar(select(func.count()).select_from(Questao))
    assert result["erros"] == 2
    assert result["inseridas"] == 0
    assert total == 0


def test_dry_run_validates_without_creating_database(tmp_path: Path) -> None:
    database_path = tmp_path / "dry-run.db"
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{database_path}",
        media_dir=ROOT / "data" / "imagens",
    )
    result = import_file(EXAMPLE, dry_run=True, settings=settings)
    assert result == {"inseridas": 0, "atualizadas": 0, "ignoradas": 16, "erros": 0}
    assert not database_path.exists()


def test_directory_import_reads_json_files(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'directory.db'}",
        media_dir=ROOT / "data" / "imagens",
    )
    source_directory = tmp_path / "source"
    source_directory.mkdir()
    (source_directory / EXAMPLE.name).write_text(
        EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8"
    )
    (source_directory / REAL_2026.name).write_text(
        REAL_2026.read_text(encoding="utf-8"), encoding="utf-8"
    )
    result = import_path(source_directory, settings=settings)
    assert result["inseridas"] == 61


def test_2025_questions_are_added_without_replacing_2026(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'multiple-years.db'}",
        media_dir=ROOT / "data" / "imagens",
    )

    import_file(REAL_2026, settings=settings)
    result = import_file(REAL_2025, settings=settings)
    factory = make_session_factory(settings.database_url)
    with factory() as session:
        counts_by_year = dict(
            session.execute(
                select(Prova.ano, func.count(Questao.id))
                .join(Questao, Questao.prova_id == Prova.id)
                .group_by(Prova.ano)
            ).all()
        )
        total = session.scalar(select(func.count()).select_from(Questao))

    assert result == {"inseridas": 45, "atualizadas": 0, "ignoradas": 0, "erros": 0}
    assert counts_by_year == {2025: 45, 2026: 45}
    assert total == 90


def test_real_dataset_replaces_only_fictional_questions(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'replacement.db'}",
        media_dir=ROOT / "data" / "imagens",
    )
    import_file(EXAMPLE, settings=settings)

    result = import_path(REAL_2026, settings=settings, replace_examples=True)
    factory = make_session_factory(settings.database_url)
    with factory() as session:
        total = session.scalar(select(func.count()).select_from(Questao))
        examples = session.scalar(
            select(func.count()).select_from(Questao).where(Questao.exemplo.is_(True))
        )
        annulled = session.scalar(
            select(func.count()).select_from(Questao).where(Questao.anulada.is_(True))
        )
        proof_years = session.scalars(select(Prova.ano)).all()

    assert result == {"inseridas": 45, "atualizadas": 0, "ignoradas": 0, "erros": 0}
    assert total == 45
    assert examples == 0
    assert annulled == 1
    assert proof_years == [2026]
