"""Interface desktop do Ninja Crawler com identidade visual da NinjaSoft."""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image

from config import CrawlerSettings, load_settings
from extrator import CrawlOptions, CrawlSummary, crawl_site

SOURCE_ASSET_DIR = Path(__file__).resolve().parent / "assets"
INSTALLED_ASSET_DIR = Path(sys.prefix) / "share" / "ninja-crawler" / "assets"
ASSET_DIR = SOURCE_ASSET_DIR if SOURCE_ASSET_DIR.exists() else INSTALLED_ASSET_DIR

ColorValue = str | tuple[str, str]
COLORS: dict[str, ColorValue] = {
    "bg": ("#F4F4F6", "#0B0D20"),
    "bg_deep": ("#FFFFFF", "#060710"),
    "surface": ("#FFFFFF", "#121631"),
    "surface_strong": ("#ECEAF8", "#1A1F42"),
    "border": ("#DAD8E8", "#272D59"),
    "text": ("#17162A", "#F5F4FF"),
    "muted": ("#66657A", "#B9BBD1"),
    "accent": ("#6941C6", "#9D72EF"),
    "accent_hover": ("#7B55D1", "#B993FF"),
    "success": ("#178B62", "#55D6A3"),
    "danger": ("#C23B55", "#EF7C8E"),
}

FORMAT_LABELS = {
    "Markdown · pronto para RAG": "md",
    "Texto simples · TXT": "txt",
}


@dataclass(frozen=True, slots=True)
class CrawlFormData:
    """Valores editáveis da GUI antes da conversão para o domínio."""

    base_url: str
    output_dir: str
    pdf_dir: str
    max_depth: str
    max_pages: str
    politeness_delay: str
    output_format: str
    same_domain_only: bool
    respect_robots_txt: bool
    download_pdfs: bool
    headless: bool


def build_crawl_options(settings: CrawlerSettings, form: CrawlFormData) -> CrawlOptions:
    """Valida o formulário e produz opções completas para o crawler."""
    try:
        max_depth = int(form.max_depth)
        max_pages = int(form.max_pages)
        politeness_delay = float(form.politeness_delay.replace(",", "."))
    except ValueError as error:
        raise ValueError("Profundidade, limite e intervalo devem ser numéricos.") from error

    output_dir = Path(form.output_dir).expanduser()
    pdf_dir = Path(form.pdf_dir).expanduser()
    if not form.output_dir.strip():
        raise ValueError("Escolha a pasta dos documentos extraídos.")
    if form.download_pdfs and not form.pdf_dir.strip():
        raise ValueError("Escolha a pasta dos PDFs ou desative o download.")

    options = replace(
        CrawlOptions.from_settings(settings),
        base_url=form.base_url.strip(),
        output_dir=output_dir,
        pdf_dir=pdf_dir,
        max_depth=max_depth,
        max_pages=max_pages,
        politeness_delay=politeness_delay,
        output_format=form.output_format,
        same_domain_only=form.same_domain_only,
        respect_robots_txt=form.respect_robots_txt,
        download_pdfs=form.download_pdfs,
        headless=form.headless,
    )
    options.validate()
    return options


class NinjaCrawlerApp(ctk.CTk):
    """Janela principal para configurar e acompanhar rastreamentos web."""

    POLL_INTERVAL_MS = 100

    def __init__(self) -> None:
        """Carrega a configuração e monta a interface sem abrir o navegador."""
        initial_theme = os.getenv("NINJA_CRAWLER_THEME", "dark").lower()
        self.initial_theme = initial_theme if initial_theme in {"dark", "light"} else "dark"
        ctk.set_appearance_mode(self.initial_theme)
        super().__init__(fg_color=COLORS["bg"])

        self.settings = load_settings()
        self.worker: threading.Thread | None = None
        self.stop_event = threading.Event()
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.close_requested = False

        self.title("Ninja Crawler · NinjaSoft")
        self.geometry("1180x860")
        self.minsize(1020, 740)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self._create_variables()
        self._build_sidebar()
        self._build_workspace()
        self.after(self.POLL_INTERVAL_MS, self._drain_events)

    def _create_variables(self) -> None:
        """Centraliza o estado editável dos controles."""
        format_label = next(
            (label for label, code in FORMAT_LABELS.items() if code == self.settings.output_format),
            "Markdown · pronto para RAG",
        )
        self.url_var = ctk.StringVar(value=self.settings.base_url)
        self.output_var = ctk.StringVar(value=str(self.settings.output_dir))
        self.pdf_var = ctk.StringVar(value=str(self.settings.pdf_dir))
        self.depth_var = ctk.StringVar(value=str(self.settings.max_depth))
        self.pages_var = ctk.StringVar(value=str(self.settings.max_pages))
        self.delay_var = ctk.StringVar(value=str(self.settings.politeness_delay))
        self.format_var = ctk.StringVar(value=format_label)
        self.same_domain_var = ctk.BooleanVar(value=self.settings.same_domain_only)
        self.robots_var = ctk.BooleanVar(value=self.settings.respect_robots_txt)
        self.pdf_download_var = ctk.BooleanVar(value=self.settings.download_pdfs)
        self.headless_var = ctk.BooleanVar(value=self.settings.headless)
        self.theme_var = ctk.StringVar(value=self.initial_theme)
        self.status_var = ctk.StringVar(value="Pronto para configurar o rastreamento")

    def _build_sidebar(self) -> None:
        """Monta a faixa de marca e o fluxo resumido."""
        sidebar = ctk.CTkFrame(self, width=252, corner_radius=0, fg_color=COLORS["bg_deep"])
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        sidebar.grid_columnconfigure(0, weight=1)
        sidebar.grid_rowconfigure(8, weight=1)

        dark_path = ASSET_DIR / "ninjasoft-logo.png"
        light_path = ASSET_DIR / "ninjasoft-logo-light.png"
        if dark_path.exists():
            dark_logo = Image.open(dark_path)
            light_logo = Image.open(light_path) if light_path.exists() else dark_logo
            logo_height = max(32, min(72, round(dark_logo.height * 178 / dark_logo.width)))
            self.logo_image = ctk.CTkImage(
                light_image=light_logo,
                dark_image=dark_logo,
                size=(178, logo_height),
            )
            ctk.CTkLabel(sidebar, text="", image=self.logo_image).grid(
                row=0, column=0, padx=30, pady=(34, 8), sticky="w"
            )

        ctk.CTkLabel(
            sidebar,
            text="NINJA CRAWLER",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=COLORS["accent"],
        ).grid(row=1, column=0, padx=31, pady=(0, 36), sticky="w")
        ctk.CTkLabel(
            sidebar,
            text="FLUXO DE TRABALHO",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=COLORS["muted"],
        ).grid(row=2, column=0, padx=31, pady=(0, 12), sticky="w")
        steps = (
            ("01", "Defina a origem"),
            ("02", "Limite o alcance"),
            ("03", "Extraia com respeito"),
            ("04", "Prepare o dataset"),
        )
        for row, (number, label) in enumerate(steps, start=3):
            self._add_workflow_step(sidebar, row, number, label)

        footer = ctk.CTkFrame(sidebar, fg_color="transparent")
        footer.grid(row=9, column=0, padx=30, pady=28, sticky="sew")
        footer.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            footer, text="Tema claro", font=ctk.CTkFont(size=12), text_color=COLORS["muted"]
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkSwitch(
            footer,
            text="",
            width=38,
            variable=self.theme_var,
            onvalue="light",
            offvalue="dark",
            command=self._toggle_theme,
            progress_color=COLORS["accent"],
        ).grid(row=0, column=1, sticky="e")
        ctk.CTkLabel(
            footer,
            text="Open source · coleta responsável",
            font=ctk.CTkFont(size=10),
            text_color="#777B9A",
        ).grid(row=1, column=0, columnspan=2, pady=(18, 0), sticky="w")

    @staticmethod
    def _add_workflow_step(parent: ctk.CTkFrame, row: int, number: str, label: str) -> None:
        """Adiciona uma etapa compacta à navegação lateral."""
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=row, column=0, padx=28, pady=7, sticky="ew")
        ctk.CTkLabel(
            frame,
            text=number,
            width=30,
            height=30,
            corner_radius=9,
            fg_color=COLORS["surface_strong"],
            text_color=COLORS["accent"],
            font=ctk.CTkFont(size=10, weight="bold"),
        ).grid(row=0, column=0)
        ctk.CTkLabel(frame, text=label, text_color=COLORS["muted"], font=ctk.CTkFont(size=12)).grid(
            row=0, column=1, padx=(12, 0), sticky="w"
        )

    @staticmethod
    def _new_card(parent: ctk.CTkBaseClass) -> ctk.CTkFrame:
        """Cria um cartão visual consistente com os demais produtos."""
        return ctk.CTkFrame(
            parent,
            corner_radius=16,
            fg_color=COLORS["surface"],
            border_width=1,
            border_color=COLORS["border"],
        )

    @staticmethod
    def _add_card_title(card: ctk.CTkFrame, title: str, subtitle: str) -> None:
        """Adiciona título e contexto ao início de um cartão."""
        ctk.CTkLabel(
            card,
            text=title,
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=COLORS["text"],
        ).grid(row=0, column=0, padx=22, pady=(20, 0), sticky="w")
        ctk.CTkLabel(
            card,
            text=subtitle,
            font=ctk.CTkFont(size=11),
            text_color=COLORS["muted"],
        ).grid(row=1, column=0, padx=22, pady=(3, 0), sticky="w")

    def _build_workspace(self) -> None:
        """Monta os cartões de origem, escopo, segurança e execução."""
        workspace = ctk.CTkScrollableFrame(
            self,
            corner_radius=0,
            fg_color=COLORS["bg"],
            scrollbar_button_color=COLORS["surface_strong"],
            scrollbar_button_hover_color=COLORS["accent"],
        )
        workspace.grid(row=0, column=1, sticky="nsew")
        workspace.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(workspace, fg_color="transparent")
        header.grid(row=0, column=0, padx=34, pady=(30, 20), sticky="ew")
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            header,
            text="Web crawling para datasets de IA",
            font=ctk.CTkFont(size=28, weight="bold"),
            text_color=COLORS["text"],
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            header,
            text=(
                "Rastreie conteúdo público, preserve metadados e prepare TXT ou Markdown para RAG."
            ),
            font=ctk.CTkFont(size=13),
            text_color=COLORS["muted"],
        ).grid(row=1, column=0, pady=(5, 0), sticky="w")
        ctk.CTkLabel(
            header,
            text="ROBOTS.TXT FIRST",
            width=120,
            height=28,
            corner_radius=14,
            fg_color=COLORS["surface_strong"],
            text_color=COLORS["accent"],
            font=ctk.CTkFont(size=9, weight="bold"),
        ).grid(row=0, column=1, rowspan=2, padx=(20, 0), sticky="e")

        self._build_source_card(workspace)
        options = ctk.CTkFrame(workspace, fg_color="transparent")
        options.grid(row=2, column=0, padx=34, pady=(0, 18), sticky="ew")
        options.grid_columnconfigure((0, 1), weight=1, uniform="options")
        self._build_scope_card(options)
        self._build_responsibility_card(options)
        self._build_execution_card(workspace)

    def _build_source_card(self, parent: ctk.CTkBaseClass) -> None:
        """Cria os campos da URL e dos diretórios de entrega."""
        card = self._new_card(parent)
        card.grid(row=1, column=0, padx=34, pady=(0, 18), sticky="ew")
        card.grid_columnconfigure(0, weight=1)
        self._add_card_title(
            card,
            "Origem e destino",
            "Use uma URL pública completa e mantenha cada coleta em uma pasta própria.",
        )
        self.url_entry = ctk.CTkEntry(
            card,
            textvariable=self.url_var,
            height=42,
            corner_radius=10,
            fg_color=COLORS["bg_deep"],
            border_color=COLORS["border"],
            placeholder_text="https://example.com/documentacao",
        )
        self.url_entry.grid(row=2, column=0, padx=22, pady=(17, 10), sticky="ew")

        directories = ctk.CTkFrame(card, fg_color="transparent")
        directories.grid(row=3, column=0, padx=22, pady=(0, 20), sticky="ew")
        directories.grid_columnconfigure((0, 1), weight=1, uniform="directories")
        self.output_entry = self._directory_field(
            directories,
            0,
            "Documentos TXT / Markdown",
            self.output_var,
            self._choose_output_directory,
        )
        self.pdf_entry = self._directory_field(
            directories,
            1,
            "PDFs encontrados",
            self.pdf_var,
            self._choose_pdf_directory,
        )

    def _directory_field(
        self,
        parent: ctk.CTkFrame,
        column: int,
        label: str,
        variable: ctk.StringVar,
        command: Callable[[], None],
    ) -> ctk.CTkEntry:
        """Monta um campo de diretório com seletor lateral."""
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=0, column=column, padx=(0, 7) if column == 0 else (7, 0), sticky="ew")
        frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            frame,
            text=label,
            font=ctk.CTkFont(size=10),
            text_color=COLORS["muted"],
        ).grid(row=0, column=0, columnspan=2, pady=(0, 5), sticky="w")
        entry = ctk.CTkEntry(
            frame,
            textvariable=variable,
            height=38,
            fg_color=COLORS["bg_deep"],
            border_color=COLORS["border"],
        )
        entry.grid(row=1, column=0, sticky="ew")
        ctk.CTkButton(
            frame,
            text="…",
            width=40,
            height=38,
            fg_color=COLORS["surface_strong"],
            hover_color=COLORS["border"],
            text_color=COLORS["text"],
            command=command,
        ).grid(row=1, column=1, padx=(8, 0))
        return entry

    def _build_scope_card(self, parent: ctk.CTkFrame) -> None:
        """Cria os controles que limitam o alcance da coleta."""
        card = self._new_card(parent)
        card.grid(row=0, column=0, padx=(0, 9), sticky="nsew")
        card.grid_columnconfigure((0, 1), weight=1)
        self._add_card_title(card, "Cobertura", "Defina quanto do site pode entrar na fila.")
        fields = ctk.CTkFrame(card, fg_color="transparent")
        fields.grid(row=2, column=0, columnspan=2, padx=22, pady=(16, 10), sticky="ew")
        fields.grid_columnconfigure((0, 1), weight=1)
        self.depth_entry = self._numeric_field(fields, 0, "Profundidade", self.depth_var)
        self.pages_entry = self._numeric_field(fields, 1, "Máximo de páginas", self.pages_var)
        self.format_menu = ctk.CTkOptionMenu(
            card,
            values=list(FORMAT_LABELS),
            variable=self.format_var,
            height=38,
            fg_color=COLORS["surface_strong"],
            button_color=COLORS["accent"],
        )
        self.format_menu.grid(row=3, column=0, columnspan=2, padx=22, pady=(0, 11), sticky="ew")
        self.domain_switch = ctk.CTkSwitch(
            card,
            text="Restringir ao domínio inicial",
            variable=self.same_domain_var,
            progress_color=COLORS["accent"],
            text_color=COLORS["text"],
        )
        self.domain_switch.grid(row=4, column=0, columnspan=2, padx=22, pady=(0, 20), sticky="w")

    @staticmethod
    def _numeric_field(
        parent: ctk.CTkFrame, column: int, label: str, variable: ctk.StringVar
    ) -> ctk.CTkEntry:
        """Cria um campo numérico compacto com rótulo."""
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=0, column=column, padx=(0, 6) if column == 0 else (6, 0), sticky="ew")
        frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(frame, text=label, text_color=COLORS["muted"]).grid(
            row=0, column=0, pady=(0, 5), sticky="w"
        )
        entry = ctk.CTkEntry(
            frame,
            textvariable=variable,
            height=38,
            fg_color=COLORS["bg_deep"],
            border_color=COLORS["border"],
        )
        entry.grid(row=1, column=0, sticky="ew")
        return entry

    def _build_responsibility_card(self, parent: ctk.CTkFrame) -> None:
        """Cria as salvaguardas e preferências de navegação."""
        card = self._new_card(parent)
        card.grid(row=0, column=1, padx=(9, 0), sticky="nsew")
        card.grid_columnconfigure(0, weight=1)
        self._add_card_title(card, "Navegação responsável", "Respeito ao servidor é o padrão.")

        delay_frame = ctk.CTkFrame(card, fg_color="transparent")
        delay_frame.grid(row=2, column=0, padx=22, pady=(16, 10), sticky="ew")
        delay_frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            delay_frame,
            text="Intervalo mínimo entre páginas",
            text_color=COLORS["muted"],
        ).grid(row=0, column=0, sticky="w")
        self.delay_entry = ctk.CTkEntry(
            delay_frame,
            textvariable=self.delay_var,
            width=82,
            height=36,
            fg_color=COLORS["bg_deep"],
            border_color=COLORS["border"],
        )
        self.delay_entry.grid(row=0, column=1, padx=(10, 0))
        ctk.CTkLabel(delay_frame, text="segundos", text_color=COLORS["muted"]).grid(
            row=0, column=2, padx=(7, 0)
        )

        self.robots_switch = ctk.CTkSwitch(
            card,
            text="Respeitar robots.txt",
            variable=self.robots_var,
            progress_color=COLORS["accent"],
            text_color=COLORS["text"],
        )
        self.robots_switch.grid(row=3, column=0, padx=22, pady=(0, 9), sticky="w")
        self.pdf_switch = ctk.CTkSwitch(
            card,
            text="Baixar PDFs encontrados",
            variable=self.pdf_download_var,
            progress_color=COLORS["accent"],
            text_color=COLORS["text"],
            command=self._update_pdf_state,
        )
        self.pdf_switch.grid(row=4, column=0, padx=22, pady=(0, 9), sticky="w")
        self.headless_switch = ctk.CTkSwitch(
            card,
            text="Executar navegador em segundo plano",
            variable=self.headless_var,
            progress_color=COLORS["accent"],
            text_color=COLORS["text"],
        )
        self.headless_switch.grid(row=5, column=0, padx=22, pady=(0, 20), sticky="w")

    def _build_execution_card(self, parent: ctk.CTkBaseClass) -> None:
        """Cria ações, progresso, resumo e painel de atividade."""
        card = self._new_card(parent)
        card.grid(row=3, column=0, padx=34, pady=(0, 34), sticky="ew")
        card.grid_columnconfigure(0, weight=1)
        self._add_card_title(
            card,
            "Executar coleta",
            "Confira termos de uso, privacidade e legislação antes de iniciar.",
        )
        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.grid(row=2, column=0, padx=22, pady=(16, 11), sticky="ew")
        actions.grid_columnconfigure(0, weight=1)
        self.start_button = ctk.CTkButton(
            actions,
            text="Iniciar rastreamento",
            height=44,
            corner_radius=11,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.start_crawl,
        )
        self.start_button.grid(row=0, column=0, sticky="ew")
        self.stop_button = ctk.CTkButton(
            actions,
            text="Parar",
            width=88,
            height=44,
            state="disabled",
            fg_color=COLORS["surface_strong"],
            hover_color=COLORS["border"],
            text_color=COLORS["danger"],
            command=self.stop_crawl,
        )
        self.stop_button.grid(row=0, column=1, padx=(10, 0))
        ctk.CTkButton(
            actions,
            text="Abrir resultados",
            width=130,
            height=44,
            fg_color=COLORS["surface_strong"],
            hover_color=COLORS["border"],
            text_color=COLORS["text"],
            command=self._open_output_directory,
        ).grid(row=0, column=2, padx=(10, 0))

        self.progress_bar = ctk.CTkProgressBar(card, height=7, progress_color=COLORS["accent"])
        self.progress_bar.grid(row=3, column=0, padx=22, pady=(2, 8), sticky="ew")
        self.progress_bar.set(0)
        ctk.CTkLabel(
            card,
            textvariable=self.status_var,
            text_color=COLORS["muted"],
            font=ctk.CTkFont(size=11),
        ).grid(row=4, column=0, padx=22, pady=(0, 9), sticky="w")

        self.log_text = ctk.CTkTextbox(
            card,
            height=120,
            corner_radius=10,
            fg_color=COLORS["bg_deep"],
            border_width=1,
            border_color=COLORS["border"],
            text_color=COLORS["muted"],
            font=ctk.CTkFont(family="Consolas", size=10),
            state="disabled",
            wrap="word",
        )
        self.log_text.grid(row=5, column=0, padx=22, pady=(0, 20), sticky="ew")
        self._update_pdf_state()

    def _toggle_theme(self) -> None:
        """Alterna o tema sem reconstruir a janela."""
        ctk.set_appearance_mode(self.theme_var.get())

    def _choose_output_directory(self) -> None:
        """Seleciona o diretório dos documentos extraídos."""
        selected = filedialog.askdirectory(
            title="Escolher pasta dos documentos", initialdir=self.output_var.get()
        )
        if selected:
            self.output_var.set(selected)

    def _choose_pdf_directory(self) -> None:
        """Seleciona o diretório reservado aos PDFs."""
        selected = filedialog.askdirectory(
            title="Escolher pasta dos PDFs", initialdir=self.pdf_var.get()
        )
        if selected:
            self.pdf_var.set(selected)

    def _update_pdf_state(self) -> None:
        """Bloqueia o destino de PDFs quando o download está desativado."""
        state = "normal" if self.pdf_download_var.get() else "disabled"
        self.pdf_entry.configure(state=state)

    def _form_data(self) -> CrawlFormData:
        """Captura uma fotografia consistente dos controles."""
        return CrawlFormData(
            base_url=self.url_var.get(),
            output_dir=self.output_var.get(),
            pdf_dir=self.pdf_var.get(),
            max_depth=self.depth_var.get(),
            max_pages=self.pages_var.get(),
            politeness_delay=self.delay_var.get(),
            output_format=FORMAT_LABELS[self.format_var.get()],
            same_domain_only=self.same_domain_var.get(),
            respect_robots_txt=self.robots_var.get(),
            download_pdfs=self.pdf_download_var.get(),
            headless=self.headless_var.get(),
        )

    def start_crawl(self) -> None:
        """Valida a configuração e inicia o crawler fora da thread gráfica."""
        if self.worker and self.worker.is_alive():
            messagebox.showinfo("Coleta em andamento", "Já existe um rastreamento ativo.")
            return
        try:
            options = build_crawl_options(self.settings, self._form_data())
        except ValueError as error:
            messagebox.showwarning("Revise a configuração", str(error), parent=self)
            return

        if not options.respect_robots_txt:
            confirmed = messagebox.askyesno(
                "robots.txt desativado",
                "Continuar sem aplicar as regras publicadas pelo site?",
                parent=self,
            )
            if not confirmed:
                return
        if not options.same_domain_only:
            confirmed = messagebox.askyesno(
                "Escopo ampliado",
                "Links externos também poderão entrar na fila. Deseja continuar?",
                parent=self,
            )
            if not confirmed:
                return

        self.stop_event.clear()
        self.progress_bar.set(0)
        self.status_var.set("Preparando o navegador Chromium…")
        self._set_running_state(True)
        self.append_log(
            f"Início: {options.base_url} · profundidade {options.max_depth} · "
            f"limite {options.max_pages}"
        )
        self.worker = threading.Thread(
            target=self._run_crawler,
            args=(options,),
            name="crawler-worker",
            daemon=True,
        )
        self.worker.start()

    def _run_crawler(self, options: CrawlOptions) -> None:
        """Executa o crawler e encaminha eventos para a thread gráfica."""
        try:
            summary = crawl_site(
                options,
                stop_event=self.stop_event,
                log=lambda message: self.events.put(("log", message)),
                progress=lambda done, limit, pending: self.events.put(
                    ("progress", (done, limit, pending))
                ),
            )
        except Exception as error:
            self.events.put(("error", error))
        else:
            self.events.put(("done", summary))

    def stop_crawl(self) -> None:
        """Solicita uma parada cooperativa após a operação em curso."""
        if self.worker and self.worker.is_alive():
            self.stop_event.set()
            self.stop_button.configure(state="disabled")
            self.status_var.set("Parada solicitada; concluindo a página atual…")
            self.append_log("Parada solicitada pelo usuário.")

    def _drain_events(self) -> None:
        """Aplica na GUI os eventos produzidos pela thread de trabalho."""
        # Widgets Tk só podem ser atualizados com segurança pela thread principal.
        try:
            while True:
                event_name, payload = self.events.get_nowait()
                if event_name == "log":
                    self.append_log(str(payload))
                elif event_name == "progress":
                    done, limit, pending = payload  # type: ignore[misc]
                    self.progress_bar.set(min(done / max(limit, 1), 1.0))
                    self.status_var.set(
                        f"{done} página(s) visitada(s) · {pending} endereço(s) na fila"
                    )
                elif event_name == "done":
                    self._finish_crawl(payload)  # type: ignore[arg-type]
                elif event_name == "error":
                    self._fail_crawl(payload)
        except queue.Empty:
            pass

        if self.close_requested and not (self.worker and self.worker.is_alive()):
            self.destroy()
            return
        self.after(self.POLL_INTERVAL_MS, self._drain_events)

    def _finish_crawl(self, summary: CrawlSummary) -> None:
        """Apresenta os contadores finais e libera uma nova execução."""
        status = "Rastreamento interrompido" if summary.cancelled else "Rastreamento concluído"
        self.status_var.set(
            f"{status} · {summary.saved_documents} documento(s) · "
            f"{summary.downloaded_pdfs} PDF(s) · {summary.failed_urls} falha(s)"
        )
        if not summary.cancelled:
            self.progress_bar.set(1)
        self._set_running_state(False)

    def _fail_crawl(self, error: object) -> None:
        """Registra uma falha não recuperável e restaura os controles."""
        self.append_log(f"Falha no rastreamento: {error}")
        self.status_var.set("Não foi possível concluir o rastreamento.")
        self._set_running_state(False)
        messagebox.showerror("Falha no rastreamento", str(error), parent=self)

    def _set_running_state(self, running: bool) -> None:
        """Habilita ou bloqueia campos conforme a execução."""
        state = "disabled" if running else "normal"
        for widget in (
            self.url_entry,
            self.output_entry,
            self.depth_entry,
            self.pages_entry,
            self.delay_entry,
            self.format_menu,
            self.domain_switch,
            self.robots_switch,
            self.pdf_switch,
            self.headless_switch,
        ):
            widget.configure(state=state)
        self.pdf_entry.configure(
            state="disabled" if running or not self.pdf_download_var.get() else "normal"
        )
        self.start_button.configure(state="disabled" if running else "normal")
        self.stop_button.configure(state="normal" if running else "disabled")

    def append_log(self, message: str) -> None:
        """Acrescenta uma linha ao painel de atividade."""
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"{message}\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    @staticmethod
    def _open_path(path: Path) -> None:
        """Abre um diretório com o aplicativo padrão do sistema."""
        if sys.platform == "win32":
            os.startfile(path)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])

    def _open_output_directory(self) -> None:
        """Cria e abre o diretório configurado para os documentos."""
        output_dir = Path(self.output_var.get()).expanduser().resolve()
        output_dir.mkdir(parents=True, exist_ok=True)
        self._open_path(output_dir)

    def _on_close(self) -> None:
        """Confirma o fechamento quando existe uma coleta em andamento."""
        if self.worker and self.worker.is_alive():
            should_close = messagebox.askyesno(
                "Rastreamento em andamento",
                "Deseja solicitar a parada e fechar após a página atual?",
                parent=self,
            )
            if not should_close:
                return
            self.close_requested = True
            self.stop_crawl()
            return
        self.destroy()


# Mantém compatibilidade para integrações que importavam o nome anterior.
CrawlerApp = NinjaCrawlerApp


def main() -> None:
    """Abre a interface gráfica do Ninja Crawler."""
    NinjaCrawlerApp().mainloop()


if __name__ == "__main__":
    main()
