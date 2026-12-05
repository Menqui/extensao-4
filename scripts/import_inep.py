import argparse
import json
import logging
import re
import sys
import unicodedata
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, cast
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.import_data import import_path  # noqa: E402

OFFICIAL_INDEX = (
    "https://www.gov.br/inep/pt-br/areas-de-atuacao/"
    "avaliacao-e-exames-educacionais/enem/provas-e-gabaritos"
)
QUESTION_NUMBERS = range(136, 181)
MAX_DOWNLOAD_BYTES = 100 * 1024 * 1024
logger = logging.getLogger("import_inep")
QuestionDraft = dict[str, object]


class PDFLinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        href = dict(attrs).get("href")
        if href:
            self._href = href
            self._text = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href is not None:
            self.links.append((self._href, " ".join(self._text).strip()))
            self._href = None
            self._text = []


def normalize(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(char for char in normalized if not unicodedata.combining(char)).lower()


def is_official_url(url: str) -> bool:
    hostname = (urlparse(url).hostname or "").lower()
    return hostname == "gov.br" or hostname.endswith(".gov.br")


def fetch_bytes(url: str, max_bytes: int = MAX_DOWNLOAD_BYTES) -> bytes:
    if not is_official_url(url):
        raise ValueError("A origem deve ser um endereço HTTPS oficial do domínio gov.br.")
    if urlparse(url).scheme != "https":
        raise ValueError("A origem oficial precisa usar HTTPS.")
    request = Request(url, headers={"User-Agent": "ExploradorENEM/1.0"})
    with urlopen(request, timeout=45) as response:
        final_url = response.geturl()
        if not is_official_url(final_url) or urlparse(final_url).scheme != "https":
            raise ValueError("O endereço oficial redirecionou para um domínio não autorizado.")
        content_length = response.headers.get("Content-Length")
        if content_length and int(content_length) > max_bytes:
            raise ValueError("O arquivo excede o limite de download de 100 MB.")
        data = cast(bytes, response.read(max_bytes + 1))
    if len(data) > max_bytes:
        raise ValueError("O arquivo excede o limite de download de 100 MB.")
    return data


def find_exam_pdf(index_html: str, page_url: str, year: int, application: str, color: str) -> str:
    parser = PDFLinkParser()
    parser.feed(index_html)
    matching: list[str] = []
    color_normalized = normalize(color)

    for href, label in parser.links:
        candidate_url = urljoin(page_url, href)
        if not is_official_url(candidate_url) or urlparse(candidate_url).scheme != "https":
            continue
        if not urlparse(candidate_url).path.lower().endswith(".pdf"):
            continue

        description = normalize(f"{label} {candidate_url}")
        if str(year) not in description or color_normalized not in description:
            continue
        if any(word in description for word in ("gabarito", "resposta", "resultado")):
            continue
        if not any(marker in description for marker in ("d2", "dia 2", "2o dia", "segundo dia")):
            continue

        if application == "reaplicacao" and not any(
            marker in description for marker in ("reaplicacao", "ppl")
        ):
            continue
        if application == "digital" and "digital" not in description:
            continue
        if application == "regular" and any(
            marker in description for marker in ("reaplicacao", "ppl", "digital")
        ):
            continue
        matching.append(candidate_url)

    unique_urls = sorted(set(matching))
    if len(unique_urls) != 1:
        if unique_urls:
            detail = "Mais de um PDF corresponde aos filtros: " + ", ".join(unique_urls)
        else:
            detail = (
                "Nenhum caderno do segundo dia corresponde aos filtros. "
                "A página do INEP pode ter mudado ou carregado os links dinamicamente."
            )
        raise ValueError(detail)
    return unique_urls[0]


def extract_pdf_text(pdf_data: bytes) -> str:
    pdf_module = cast(Any, pymupdf)
    with pdf_module.open(stream=pdf_data, filetype="pdf") as document:
        return "\n".join(page.get_text("text") for page in document)


def split_question_blocks(text: str, start: int = 136, end: int = 180) -> list[tuple[int, str]]:
    number_pattern = "|".join(str(number) for number in range(start, end + 1))
    heading = re.compile(
        rf"(?mi)^[ \t]*(?:quest[aã]o[ \t]*)?({number_pattern})"
        r"(?:[.)][ \t]*|[ \t]+|(?=\r?$))"
    )
    starts = list(heading.finditer(text))
    blocks: list[tuple[int, str]] = []
    seen: set[int] = set()
    for index, match in enumerate(starts):
        number = int(match.group(1))
        if number in seen:
            continue
        seen.add(number)
        block_end = starts[index + 1].start() if index + 1 < len(starts) else len(text)
        blocks.append((number, text[match.end() : block_end].strip()))
    return blocks


def parse_alternatives(block: str) -> tuple[str, dict[str, str]] | None:
    marker = re.compile(r"(?m)^[ \t]*\(?([A-E])(?:\)|\.|:)[ \t]*(.*)$")
    matches = list(marker.finditer(block))
    if [match.group(1) for match in matches] != ["A", "B", "C", "D", "E"]:
        return None

    statement = block[: matches[0].start()].strip()
    alternatives: dict[str, str] = {}
    for index, match in enumerate(matches):
        stop = matches[index + 1].start() if index + 1 < len(matches) else len(block)
        option_text = " ".join([match.group(2), block[match.end() : stop]])
        option_text = " ".join(option_text.split())
        if not option_text:
            return None
        alternatives[match.group(1)] = option_text
    statement = " ".join(statement.split())
    if not statement:
        return None
    return statement, alternatives


def extract_questions(
    text: str, year: int, application: str, color: str, source_url: str
) -> list[QuestionDraft]:
    records: list[QuestionDraft] = []
    for number, block in split_question_blocks(text):
        parsed = parse_alternatives(block)
        if parsed is None:
            logger.warning(
                "Questão %d não importada: não foi possível identificar com segurança "
                "o enunciado e as cinco alternativas.",
                number,
            )
            continue
        statement, alternatives = parsed
        records.append(
            {
                "ano": year,
                "aplicacao": application,
                "area": "matematica",
                "numero_original": number,
                "enunciado": statement,
                "alternativas": alternatives,
                "gabarito": None,
                "assunto_principal": None,
                "assuntos_secundarios": [],
                "anulada": False,
                "status": "rascunho",
                "exemplo": False,
                "fonte_url": source_url,
                "prova": f"ENEM {year} — {application} — caderno {color} (extração automática)",
            }
        )
    return records


def load_pdf_url(args: argparse.Namespace) -> str:
    if args.pdf_url is not None:
        pdf_url = str(args.pdf_url)
        if not is_official_url(pdf_url):
            raise ValueError("--pdf-url deve apontar para um domínio HTTPS oficial gov.br.")
        return pdf_url
    index_html = fetch_bytes(args.index_url, max_bytes=20 * 1024 * 1024).decode(
        "utf-8", errors="replace"
    )
    return find_exam_pdf(index_html, args.index_url, args.year, args.application, args.color)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Baixa um caderno oficial do INEP e importa extrações como rascunhos."
    )
    parser.add_argument("--year", type=int, required=True, help="Ano da edição do ENEM.")
    parser.add_argument(
        "--application",
        choices=("regular", "reaplicacao", "digital"),
        default="regular",
        help="Aplicação da prova (padrão: regular).",
    )
    parser.add_argument(
        "--color",
        choices=("azul", "amarelo", "branco", "cinza", "rosa"),
        default="azul",
        help="Cor do caderno, usada para localizar a prova correta.",
    )
    parser.add_argument(
        "--index-url", default=OFFICIAL_INDEX, help="Página oficial de provas do INEP."
    )
    parser.add_argument("--pdf-url", help="URL direta HTTPS de um PDF oficial do INEP.")
    parser.add_argument(
        "--json-only",
        action="store_true",
        help="Gera o JSON de rascunhos sem gravar os registros no banco.",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    try:
        source_url = load_pdf_url(args)
        pdf_data = fetch_bytes(source_url)
        if not pdf_data.startswith(b"%PDF-"):
            raise ValueError("A URL selecionada não retornou um arquivo PDF.")
        text = extract_pdf_text(pdf_data)
        records = extract_questions(text, args.year, args.application, args.color, source_url)
        if not records:
            raise ValueError(
                "Nenhuma questão pôde ser extraída com segurança. "
                "O PDF pode ser digitalizado ou ter outro layout."
            )

        output = (
            ROOT
            / "data"
            / "questoes"
            / (f"inep_{args.year}_{args.application}_{args.color}_rascunho.json")
        )
        output.write_text(
            json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"PDF oficial: {source_url}")
        print(f"Rascunhos extraídos: {len(records)}; arquivo: {output.relative_to(ROOT)}")
        print(
            "Revisão necessária: extração de figuras, gabaritos e assuntos não é automática; "
            "os registros permanecem invisíveis na API."
        )
        if not args.json_only:
            counts = import_path(output)
            print(json.dumps(counts, ensure_ascii=False))
            if counts["erros"]:
                return 1
        return 0
    except (OSError, ValueError, TimeoutError) as error:
        logger.error("%s", error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
