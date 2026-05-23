"""Security validation tests for CLI path handling."""

from typer.testing import CliRunner

from pdf2md.cli import app

runner = CliRunner()


class TestPathTraversal:
    def test_convert_rejects_traversal_in_output(self, tmp_path):
        pdf = tmp_path / "paper.pdf"
        pdf.write_text("fake")

        result = runner.invoke(
            app, ["convert", str(pdf), "--output", "../outside.md"]
        )
        assert result.exit_code != 0
        assert "traversal" in result.output.lower() or "cannot contain" in result.output.lower()

    def test_convert_rejects_traversal_in_config(self, tmp_path):
        pdf = tmp_path / "paper.pdf"
        pdf.write_text("fake")

        result = runner.invoke(
            app, ["convert", str(pdf), "--config", "../../etc/shadow"]
        )
        assert result.exit_code != 0
        assert "traversal" in result.output.lower() or "cannot contain" in result.output.lower()

    def test_batch_rejects_traversal_in_input_dir(self):
        result = runner.invoke(app, ["batch", "../../sensitive"])
        assert result.exit_code != 0
        assert "traversal" in result.output.lower() or "cannot contain" in result.output.lower()
