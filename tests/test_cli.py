"""CLI tests using real temporary files instead of global Path mocks."""

from pathlib import Path
from unittest.mock import Mock, patch

from typer.testing import CliRunner

from pdf2md.cli import app

runner = CliRunner()


class TestConvertCommand:
    @patch("pdf2md.cli.convert_pdf")
    @patch("pdf2md.cli.Settings.from_sources")
    def test_convert_basic(self, mock_settings, mock_convert, tmp_path):
        mock_settings.return_value = Mock(
            device="cpu", force_ocr=False, use_llm=False, redo_inline_math=False
        )
        pdf = tmp_path / "paper.pdf"
        pdf.write_text("fake pdf content")
        mock_convert.return_value = tmp_path / "paper.md"

        result = runner.invoke(app, ["convert", str(pdf)])

        assert result.exit_code == 0
        mock_convert.assert_called_once()

    @patch("pdf2md.cli.convert_pdf")
    @patch("pdf2md.cli.Settings.from_sources")
    def test_convert_with_options(self, mock_settings, mock_convert, tmp_path):
        mock_settings.return_value = Mock(
            device="cuda", force_ocr=True, use_llm=True, redo_inline_math=False
        )
        pdf = tmp_path / "paper.pdf"
        pdf.write_text("fake")
        out = tmp_path / "output" / "paper.md"
        mock_convert.return_value = out

        result = runner.invoke(app, [
            "convert", str(pdf),
            "--output", str(out),
            "--use-llm",
            "--force-ocr",
            "--device", "cuda",
        ])

        assert result.exit_code == 0
        mock_convert.assert_called_once()

    @patch("pdf2md.cli.convert_pdf")
    @patch("pdf2md.cli.Settings.from_sources")
    def test_convert_with_redo_inline_math(self, mock_settings, mock_convert, tmp_path):
        mock_settings.return_value = Mock(
            device="cpu", force_ocr=False, use_llm=False, redo_inline_math=True,
        )
        pdf = tmp_path / "paper.pdf"
        pdf.write_text("fake")
        mock_convert.return_value = tmp_path / "paper.md"

        result = runner.invoke(app, [
            "convert", str(pdf), "--redo-inline-math",
        ])

        assert result.exit_code == 0
        mock_convert.assert_called_once()

    def test_convert_rejects_nonexistent_file(self, tmp_path):
        missing = tmp_path / "missing.pdf"
        result = runner.invoke(app, ["convert", str(missing)])
        assert result.exit_code == 1
        assert "not found" in result.output.lower()

    def test_convert_rejects_non_pdf(self, tmp_path):
        txt = tmp_path / "paper.txt"
        txt.write_text("not a pdf")
        result = runner.invoke(app, ["convert", str(txt)])
        assert result.exit_code == 1
        assert "pdf" in result.output.lower()


class TestBatchCommand:
    @patch("pdf2md.cli.convert_pdf")
    @patch("pdf2md.cli.Settings.from_sources")
    def test_batch_with_pdf_files(self, mock_settings, mock_convert, tmp_path):
        mock_settings.return_value = Mock(
            device="cpu", force_ocr=False, use_llm=False, redo_inline_math=False
        )
        pdf_dir = tmp_path / "pdfs"
        pdf_dir.mkdir()
        (pdf_dir / "paper1.pdf").write_text("fake")
        (pdf_dir / "paper2.pdf").write_text("fake")
        mock_convert.return_value = tmp_path / "out.md"

        result = runner.invoke(app, ["batch", str(pdf_dir)])

        assert result.exit_code == 0
        assert mock_convert.call_count == 2

    @patch("pdf2md.cli.convert_pdf")
    @patch("pdf2md.cli.Settings.from_sources")
    def test_batch_with_redo_inline_math(self, mock_settings, mock_convert, tmp_path):
        mock_settings.return_value = Mock(
            device="cpu", force_ocr=False, use_llm=False, redo_inline_math=True,
        )
        pdf_dir = tmp_path / "pdfs"
        pdf_dir.mkdir()
        (pdf_dir / "paper1.pdf").write_text("fake")
        mock_convert.return_value = tmp_path / "out.md"

        result = runner.invoke(app, ["batch", str(pdf_dir), "--redo-inline-math"])

        assert result.exit_code == 0
        mock_convert.assert_called_once()

    def test_batch_with_no_pdfs(self, tmp_path):
        empty_dir = tmp_path / "empty"
        empty_dir.mkdir()
        result = runner.invoke(app, ["batch", str(empty_dir)])
        assert result.exit_code == 0
        assert "No PDF files found" in result.output

    def test_batch_rejects_nonexistent_dir(self, tmp_path):
        missing = tmp_path / "missing"
        result = runner.invoke(app, ["batch", str(missing)])
        assert result.exit_code == 1
        assert "not found" in result.output.lower()


class TestVerboseFlag:
    @patch("pdf2md.cli.convert_pdf")
    @patch("pdf2md.cli.Settings.from_sources")
    def test_verbose_flag_runs_without_error(self, mock_settings, mock_convert, tmp_path):
        mock_settings.return_value = Mock(
            device="cpu", force_ocr=False, use_llm=False, redo_inline_math=False
        )
        pdf = tmp_path / "paper.pdf"
        pdf.write_text("fake")
        mock_convert.return_value = tmp_path / "paper.md"

        result = runner.invoke(app, ["--verbose", "convert", str(pdf)])

        assert result.exit_code == 0
        mock_convert.assert_called_once()


class TestConfigCommand:
    @patch("pdf2md.cli.get_config_path")
    @patch("pdf2md.cli.load_config")
    def test_config_shows_current(self, mock_load, mock_path):
        mock_path.return_value = Path("/home/user/.pdf2md/config.yaml")
        mock_load.return_value = {"device": "cpu", "use_llm": False}

        result = runner.invoke(app, ["config"])

        assert result.exit_code == 0
        assert "device" in result.output


class TestConfigMasking:
    @patch("pdf2md.cli.get_config_path")
    @patch("pdf2md.cli.load_config")
    def test_masks_api_key(self, mock_load, mock_path):
        mock_path.return_value = Path("/home/user/.pdf2md/config.yaml")
        mock_load.return_value = {"llm_api_key": "sk-secret123456789"}

        result = runner.invoke(app, ["config"])

        assert result.exit_code == 0
        assert "sk-secret" not in result.output
        assert "***" in result.output

    @patch("pdf2md.cli.get_config_path")
    @patch("pdf2md.cli.load_config")
    def test_masks_secret_token(self, mock_load, mock_path):
        mock_path.return_value = Path("/home/user/.pdf2md/config.yaml")
        mock_load.return_value = {"auth_token": "bearer-secret123"}

        result = runner.invoke(app, ["config"])

        assert result.exit_code == 0
        assert "bearer-secret" not in result.output
        assert "***" in result.output

    @patch("pdf2md.cli.get_config_path")
    @patch("pdf2md.cli.load_config")
    def test_does_not_mask_safe_values(self, mock_load, mock_path):
        mock_path.return_value = Path("/home/user/.pdf2md/config.yaml")
        mock_load.return_value = {"device": "cuda", "model": "MiniMax-M2.7"}

        result = runner.invoke(app, ["config"])

        assert result.exit_code == 0
        assert "cuda" in result.output
        assert "MiniMax-M2.7" in result.output
