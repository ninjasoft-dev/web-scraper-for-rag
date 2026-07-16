"""Testes das regras de formulário independentes da janela gráfica."""

from __future__ import annotations

import unittest

from app import CrawlFormData, build_crawl_options
from config import load_settings


class CrawlFormTests(unittest.TestCase):
    """Confere a conversão dos controles para opções do crawler."""

    def test_form_builds_complete_options(self) -> None:
        """Converte números, formato e salvaguardas sem perder valores."""
        form = CrawlFormData(
            base_url="https://example.com/docs",
            output_dir="saida/documentos",
            pdf_dir="saida/pdfs",
            max_depth="3",
            max_pages="25",
            politeness_delay="1,5",
            output_format="md",
            same_domain_only=True,
            respect_robots_txt=True,
            download_pdfs=False,
            headless=True,
        )

        options = build_crawl_options(load_settings(), form)

        self.assertEqual(options.max_depth, 3)
        self.assertEqual(options.max_pages, 25)
        self.assertEqual(options.politeness_delay, 1.5)
        self.assertEqual(options.output_format, "md")
        self.assertFalse(options.download_pdfs)

    def test_form_rejects_invalid_numbers(self) -> None:
        """Explica campos numéricos inválidos antes de abrir o navegador."""
        form = CrawlFormData(
            base_url="https://example.com",
            output_dir="saida",
            pdf_dir="pdf",
            max_depth="muitas",
            max_pages="10",
            politeness_delay="1",
            output_format="txt",
            same_domain_only=True,
            respect_robots_txt=True,
            download_pdfs=True,
            headless=True,
        )
        with self.assertRaisesRegex(ValueError, "devem ser numéricos"):
            build_crawl_options(load_settings(), form)


if __name__ == "__main__":
    unittest.main()
