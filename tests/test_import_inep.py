import json
from pathlib import Path

import pymupdf
from sqlalchemy import select

from app.config import Settings
from app.db import make_session_factory
from app.models import Questao
from app.repositories import QuestaoRepository
from scripts.import_data import import_file
from scripts.import_inep import extract_pdf_text, extract_questions, find_exam_pdf

SAMPLE_TEXT = """136
Enunciado de teste com dados do problema.
A) Primeira alternativa
B) Segunda alternativa
C) Terceira alternativa
D) Quarta alternativa
E) Quinta alternativa
137
Outro enunciado.
A) Alternativa A
B) Alternativa B
C) Alternativa C
D) Alternativa D
E) Alternativa E
"""


def test_extracts_only_complete_questions_as_review_drafts() -> None:
    records = extract_questions(
        SAMPLE_TEXT,
        year=2024,
        application="regular",
        color="azul",
        source_url="https://download.inep.gov.br/enem/prova.pdf",
    )

    assert [record["numero_original"] for record in records] == [136, 137]
    assert records[0]["alternativas"]["E"] == "Quinta alternativa"
    assert records[0]["status"] == "rascunho"
    assert records[0]["gabarito"] is None
    assert records[0]["assunto_principal"] is None


def test_extracts_text_from_pdf() -> None:
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), SAMPLE_TEXT)
    pdf_data = document.tobytes()
    document.close()

    text = extract_pdf_text(pdf_data)

    assert "Enunciado de teste" in text
    assert (
        len(
            extract_questions(
                text, 2024, "regular", "azul", "https://download.inep.gov.br/prova.pdf"
            )
        )
        == 2
    )


def test_discovers_inep_pdf_matching_year_application_color() -> None:
    html = """
    <a href="https://download.inep.gov.br/enem/2024_PV_D2_CD1_AZUL.pdf">
      ENEM 2024 — Caderno azul — 2º dia
    </a>
    <a href="https://download.inep.gov.br/enem/2024_GAB_D2_CD1_AZUL.pdf">
      Gabarito azul
    </a>
    """

    url = find_exam_pdf(html, "https://www.gov.br/inep/provas", 2024, "regular", "azul")

    assert url.endswith("2024_PV_D2_CD1_AZUL.pdf")


def test_draft_without_answer_or_subject_is_saved_but_not_published(tmp_path: Path) -> None:
    record = extract_questions(
        SAMPLE_TEXT,
        year=2024,
        application="regular",
        color="azul",
        source_url="https://download.inep.gov.br/enem/prova.pdf",
    )[0]
    source = tmp_path / "draft.json"
    source.write_text(json.dumps([record]), encoding="utf-8")
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'draft.db'}",
        media_dir=tmp_path / "imagens",
    )

    counts = import_file(source, settings=settings)
    factory = make_session_factory(settings.database_url)
    with factory() as session:
        question = session.scalar(select(Questao))
        total, _ = QuestaoRepository(session).list_questions(
            [], [], [], [], False, "ano_desc", None, 1, 10
        )

    assert counts["inseridas"] == 1
    assert question is not None
    assert question.status == "rascunho"
    assert question.gabarito is None
    assert question.assuntos == []
    assert total == 0


def test_incomplete_question_cannot_be_imported_as_published(tmp_path: Path) -> None:
    record = extract_questions(
        SAMPLE_TEXT,
        year=2024,
        application="regular",
        color="azul",
        source_url="https://download.inep.gov.br/enem/prova.pdf",
    )[0]
    record["status"] = "publicada"
    source = tmp_path / "incomplete.json"
    source.write_text(json.dumps([record]), encoding="utf-8")
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'incomplete.db'}",
        media_dir=tmp_path / "imagens",
    )

    counts = import_file(source, settings=settings)

    assert counts["erros"] == 1
    assert counts["inseridas"] == 0


def test_annulled_published_question_can_have_no_answer_key(tmp_path: Path) -> None:
    record = extract_questions(
        SAMPLE_TEXT,
        year=2024,
        application="regular",
        color="azul",
        source_url="https://download.inep.gov.br/enem/prova.pdf",
    )[0]
    record["anulada"] = True
    source = tmp_path / "annulled.json"
    source.write_text(json.dumps([record]), encoding="utf-8")
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'annulled.db'}",
        media_dir=tmp_path / "imagens",
    )

    counts = import_file(source, settings=settings)
    factory = make_session_factory(settings.database_url)
    with factory() as session:
        question = session.scalar(select(Questao))

    assert counts["inseridas"] == 1
    assert question is not None
    assert question.anulada is True
    assert question.gabarito is None
