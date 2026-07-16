"""Testes unitários das regras independentes do navegador."""

from __future__ import annotations

import tempfile
import unittest
from collections import deque
from pathlib import Path
from threading import Event
from unittest.mock import patch

from extrator import (
    CrawlOptions,
    build_output_filename,
    crawl_site,
    download_pdf,
    enqueue_discovered_links,
    is_url_in_scope,
    normalize_url,
    save_document,
)


class FakePdfResponse:
    """Simula uma resposta HTTP transmitida em blocos."""

    def __init__(self, chunks: list[bytes], declared_size: int = 0) -> None:
        """Armazena blocos e cabeçalhos usados pelo downloader."""
        self.chunks = chunks
        self.headers = {"Content-Length": str(declared_size)} if declared_size else {}

    def __enter__(self) -> FakePdfResponse:
        """Permite usar a resposta como gerenciador de contexto."""
        return self

    def __exit__(self, *_arguments: object) -> None:
        """Finaliza o contexto sem suprimir falhas."""

    def raise_for_status(self) -> None:
        """Representa uma resposta HTTP bem-sucedida."""

    def iter_content(self, chunk_size: int) -> list[bytes]:
        """Entrega os blocos sem depender de uma conexão real."""
        return self.chunks


class FakePdfSession:
    """Devolve uma resposta previamente configurada."""

    def __init__(self, response: FakePdfResponse) -> None:
        """Guarda a resposta que será retornada por ``get``."""
        self.response = response

    def get(self, *_arguments: object, **_options: object) -> FakePdfResponse:
        """Simula o método usado por ``requests.Session``."""
        return self.response


class ExtractorHelpersTests(unittest.TestCase):
    """Valida normalização, escopo e formatos de saída."""

    def test_normalize_url_removes_tracking_parameters(self) -> None:
        """Parâmetros de campanha não devem criar páginas duplicadas."""

        normalized = normalize_url("https://Example.com/noticias/?utm_source=mail&id=42#rodape")
        self.assertEqual(normalized, "https://example.com/noticias?id=42")

    def test_scope_accepts_subdomains_but_not_similar_domains(self) -> None:
        """A comparação de domínio não pode aceitar sufixos enganosos."""

        self.assertTrue(is_url_in_scope("https://docs.example.com/a", "example.com", True))
        self.assertFalse(is_url_in_scope("https://notexample.com/a", "example.com", True))

    def test_output_filename_is_stable(self) -> None:
        """A mesma URL deve produzir sempre o mesmo nome de arquivo."""

        url = "https://example.com/uma/pagina"
        self.assertEqual(
            build_output_filename(url, "txt"),
            build_output_filename(url, "txt"),
        )
        self.assertTrue(build_output_filename(url, "txt").endswith(".txt"))

    def test_save_document_writes_plain_text(self) -> None:
        """O modo usado pela GUI deve gerar um arquivo .txt legível."""

        with tempfile.TemporaryDirectory() as temporary_directory:
            options = CrawlOptions(
                base_url="https://example.com",
                output_dir=Path(temporary_directory),
                pdf_dir=Path(temporary_directory) / "pdf",
                output_format="txt",
            )
            output_path = save_document(
                url="https://example.com/pagina",
                title="Título",
                language="pt-BR",
                modified_at="",
                content_html="<main><p>Conteúdo principal.</p></main>",
                options=options,
            )

            self.assertEqual(output_path.suffix, ".txt")
            saved_text = output_path.read_text(encoding="utf-8")
            self.assertIn("Título", saved_text)
            self.assertIn("Conteúdo principal.", saved_text)

    def test_max_depth_prevents_new_queue_entries(self) -> None:
        """Links encontrados no limite de profundidade não devem ser enfileirados."""

        options = CrawlOptions(
            base_url="https://example.com",
            output_dir=Path("saida"),
            pdf_dir=Path("pdf"),
            max_depth=1,
        )
        pending_urls: deque[tuple[str, int]] = deque()
        added = enqueue_discovered_links(
            {"https://example.com/nivel-2"},
            current_depth=1,
            options=options,
            base_hostname="example.com",
            pending_urls=pending_urls,
            queued_urls={"https://example.com"},
            visited_urls={"https://example.com"},
        )

        self.assertEqual(added, 0)
        self.assertFalse(pending_urls)

    def test_pre_cancelled_crawl_does_not_open_browser(self) -> None:
        """Uma parada antecipada deve evitar a inicialização do Playwright."""

        options = CrawlOptions(
            base_url="https://example.com",
            output_dir=Path("saida"),
            pdf_dir=Path("pdf"),
        )
        stop_event = Event()
        stop_event.set()
        with patch("extrator.sync_playwright") as playwright:
            summary = crawl_site(options, stop_event=stop_event, log=lambda _: None)

        self.assertTrue(summary.cancelled)
        playwright.assert_not_called()

    def test_options_reject_credentials_in_url(self) -> None:
        """Evita registrar acidentalmente credenciais embutidas na URL."""
        credential_url = "https://usuario:" + "senha@example.com"
        options = CrawlOptions(
            base_url=credential_url,
            output_dir=Path("saida"),
            pdf_dir=Path("pdf"),
        )
        with self.assertRaisesRegex(ValueError, "usuário ou senha"):
            options.validate()

    def test_pdf_download_validates_signature(self) -> None:
        """Aceita somente conteúdo que começa com a assinatura de PDF."""
        with tempfile.TemporaryDirectory() as temporary_directory:
            logs: list[str] = []
            path = download_pdf(
                "https://example.com/arquivo.pdf",
                Path(temporary_directory),
                FakePdfSession(FakePdfResponse([b"%P", b"DF-1.7\nconteudo"])),
                logs.append,
                max_bytes=1_024,
            )

            self.assertIsNotNone(path)
            self.assertTrue(path and path.exists())

    def test_pdf_download_enforces_declared_limit(self) -> None:
        """Recusa um arquivo grande antes de gravar seu conteúdo."""
        with tempfile.TemporaryDirectory() as temporary_directory:
            logs: list[str] = []
            path = download_pdf(
                "https://example.com/grande.pdf",
                Path(temporary_directory),
                FakePdfSession(FakePdfResponse([b"%PDF-1.7"], declared_size=2_000)),
                logs.append,
                max_bytes=1_000,
            )

            self.assertIsNone(path)
            self.assertTrue(any("exceder" in message for message in logs))


if __name__ == "__main__":
    unittest.main()
