"""Integration tests for the full CLI pipeline."""

import tempfile
from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

from pdf2md.cli import app

runner = CliRunner()


class TestIntegration:
    @patch("pdf2md.cli.convert_pdf")
    def test_convert_command_full_pipeline(self, mock_convert):
        """Test that convert command properly orchestrates config -> converter."""
        mock_convert.return_value = Path("/tmp/output.md")

        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(b"fake pdf content")
            pdf_path = f.name

        result = runner.invoke(app, ["convert", pdf_path, "--device", "cpu"])

        assert result.exit_code == 0
        mock_convert.assert_called_once()

        # Verify settings were built with correct values
        call_args = mock_convert.call_args
        assert call_args[0][0] == Path(pdf_path)
        pdf = Path(pdf_path)
        assert call_args[0][1] == pdf.parent / pdf.stem / f"{pdf.stem}.md"

    def test_config_command_shows_table(self):
        """Test that config command produces readable output."""
        result = runner.invoke(app, ["config"])

        assert result.exit_code == 0
        assert "Configuration" in result.output

    def test_batch_with_no_pdfs(self):
        """Test batch command handles empty directories gracefully."""
        with tempfile.TemporaryDirectory() as tmpdir:
            result = runner.invoke(app, ["batch", tmpdir])

            assert result.exit_code == 0
            assert "No PDF files found" in result.output
