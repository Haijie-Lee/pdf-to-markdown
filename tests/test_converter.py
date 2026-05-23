import subprocess
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from pdf2md.config import Settings
from pdf2md.converter import _prepare_env, _sanitize_error, build_llm_args, convert_pdf


class TestPrepareEnv:
    def test_sets_device_and_minimal_vars(self, monkeypatch):
        """Only PATH and TORCH_DEVICE are included; secrets are excluded."""
        monkeypatch.setenv("GITHUB_TOKEN", "ghp-secret")
        monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "aws-secret")
        settings = Settings(device="cuda")

        env = _prepare_env(settings)

        assert env["TORCH_DEVICE"] == "cuda"
        assert "PATH" in env
        assert "GITHUB_TOKEN" not in env
        assert "AWS_SECRET_ACCESS_KEY" not in env

    def test_llm_keys_not_in_env(self, monkeypatch):
        """OPENAI_API_KEY and OPENAI_BASE_URL must not leak into subprocess env."""
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
        monkeypatch.setenv("OPENAI_BASE_URL", "https://test.com")
        settings = Settings(use_llm=False)

        env = _prepare_env(settings)

        assert "OPENAI_API_KEY" not in env
        assert "OPENAI_BASE_URL" not in env
        assert env["TORCH_DEVICE"] == "cpu"

    def test_includes_platform_vars(self, monkeypatch):
        """Platform-specific vars are included when present."""
        monkeypatch.setenv("HOME", "/home/test")
        monkeypatch.setenv("USERPROFILE", "C:\\Users\\test")
        monkeypatch.setenv("SystemRoot", "C:\\Windows")
        monkeypatch.setenv("TMP", "C:\\tmp")
        monkeypatch.setenv("TEMP", "C:\\temp")
        monkeypatch.setenv("USERNAME", "test")
        settings = Settings(device="cpu")

        env = _prepare_env(settings)

        assert env["TORCH_DEVICE"] == "cpu"
        assert "PATH" in env
        assert env.get("HOME") == "/home/test"
        assert env.get("USERPROFILE") == "C:\\Users\\test"
        assert env.get("SystemRoot") == "C:\\Windows"
        assert env.get("TMP") == "C:\\tmp"
        assert env.get("TEMP") == "C:\\temp"
        assert env.get("USERNAME") == "test"


class TestConvertPdf:
    @patch("pdf2md.converter.shutil.which")
    @patch("pdf2md.converter.subprocess.run")
    def test_calls_marker_single_with_correct_args(self, mock_run, mock_which, tmp_path):
        mock_which.return_value = "/usr/bin/marker_single"
        mock_run.return_value = Mock(returncode=0, stdout="", stderr="")
        settings = Settings(device="cpu", force_ocr=False, use_llm=False)

        # Create a real PDF file for input validation
        input_pdf = tmp_path / "paper.pdf"
        input_pdf.write_text("fake pdf")

        # Set up mock marker output in temp dir
        def side_effect(*args, **kwargs):
            cmd = args[0]
            output_dir = Path(cmd[cmd.index("--output_dir") + 1])
            marker_dir = output_dir / "paper"
            marker_dir.mkdir(parents=True, exist_ok=True)
            (marker_dir / "paper.md").write_text("# Paper")
            return Mock(returncode=0, stdout="", stderr="")

        mock_run.side_effect = side_effect

        # When no images exist, markdown is placed directly at {output_dir}/{stem}.md (flattened)
        output_md = tmp_path / "output" / "paper" / "paper.md"
        result = convert_pdf(input_pdf, output_md, settings)

        mock_run.assert_called_once()
        call_kwargs = mock_run.call_args[1]
        assert "env" in call_kwargs
        assert call_kwargs["env"]["TORCH_DEVICE"] == "cpu"
        # No images produced, so output is flattened to {output_dir}/paper.md
        assert result == tmp_path / "output" / "paper.md"

    @patch("pdf2md.converter.shutil.which")
    @patch("pdf2md.converter.subprocess.run")
    def test_adds_llm_args_when_enabled(self, mock_run, mock_which, tmp_path):
        mock_which.return_value = "/usr/bin/marker_single"
        settings = Settings(
            device="cpu",
            use_llm=True,
            llm_api_key="sk-test",
            llm_base_url="https://test.com",
            llm_model="MiniMax-M2.7",
        )

        input_pdf = tmp_path / "paper.pdf"
        input_pdf.write_text("fake pdf")

        def side_effect(*args, **kwargs):
            output_dir = Path(args[0][3])  # --output_dir is 4th arg
            marker_dir = output_dir / "paper"
            marker_dir.mkdir(parents=True, exist_ok=True)
            (marker_dir / "paper.md").write_text("# Paper")
            return Mock(returncode=0, stdout="", stderr="")

        mock_run.side_effect = side_effect

        output_md = tmp_path / "paper" / "paper.md"
        convert_pdf(input_pdf, output_md, settings)

        call_args = mock_run.call_args[0][0]
        assert "--use_llm" in call_args
        assert "--llm_service" in call_args
        assert "--openai_api_key" in call_args
        assert "--openai_model" in call_args

    @patch("pdf2md.converter.shutil.which")
    @patch("pdf2md.converter.subprocess.run")
    def test_adds_force_ocr_when_enabled(self, mock_run, mock_which, tmp_path):
        mock_which.return_value = "/usr/bin/marker_single"
        settings = Settings(device="cpu", force_ocr=True)

        input_pdf = tmp_path / "paper.pdf"
        input_pdf.write_text("fake pdf")

        def side_effect(*args, **kwargs):
            output_dir = Path(args[0][3])
            marker_dir = output_dir / "paper"
            marker_dir.mkdir(parents=True, exist_ok=True)
            (marker_dir / "paper.md").write_text("# Paper")
            return Mock(returncode=0, stdout="", stderr="")

        mock_run.side_effect = side_effect

        output_md = tmp_path / "paper" / "paper.md"
        convert_pdf(input_pdf, output_md, settings)

        call_args = mock_run.call_args[0][0]
        assert "--force_ocr" in call_args

    @patch("pdf2md.converter.shutil.which")
    @patch("pdf2md.converter.subprocess.run")
    def test_raises_on_marker_failure(self, mock_run, mock_which, tmp_path):
        mock_which.return_value = "/usr/bin/marker_single"
        mock_run.side_effect = subprocess.CalledProcessError(1, "marker_single")
        settings = Settings(device="cpu")

        input_pdf = tmp_path / "paper.pdf"
        input_pdf.write_text("fake pdf")
        output_md = tmp_path / "paper" / "paper.md"

        with pytest.raises(RuntimeError, match="Marker conversion failed"):
            convert_pdf(input_pdf, output_md, settings)

    @patch("pdf2md.converter.shutil.which")
    def test_raises_when_marker_not_found(self, mock_which, tmp_path):
        mock_which.return_value = None
        settings = Settings(device="cpu")

        input_pdf = tmp_path / "paper.pdf"
        input_pdf.write_text("fake pdf")
        output_md = tmp_path / "paper" / "paper.md"

        with pytest.raises(RuntimeError, match="marker_single not found"):
            convert_pdf(input_pdf, output_md, settings)

    @patch("pdf2md.converter.shutil.which")
    @patch("pdf2md.converter.subprocess.run")
    def test_adds_redo_inline_math_when_enabled(self, mock_run, mock_which, tmp_path):
        mock_which.return_value = "/usr/bin/marker_single"
        settings = Settings(device="cpu", redo_inline_math=True)

        input_pdf = tmp_path / "paper.pdf"
        input_pdf.write_text("fake pdf")

        def side_effect(*args, **kwargs):
            output_dir = Path(args[0][3])
            marker_dir = output_dir / "paper"
            marker_dir.mkdir(parents=True, exist_ok=True)
            (marker_dir / "paper.md").write_text("# Paper")
            return Mock(returncode=0, stdout="", stderr="")

        mock_run.side_effect = side_effect

        output_md = tmp_path / "paper" / "paper.md"
        convert_pdf(input_pdf, output_md, settings)

        call_args = mock_run.call_args[0][0]
        assert "--redo_inline_math" in call_args

    @patch("pdf2md.converter.shutil.which")
    @patch("pdf2md.converter.subprocess.run")
    def test_moves_images_to_assets_dir(self, mock_run, mock_which, tmp_path):
        mock_which.return_value = "/usr/bin/marker_single"
        settings = Settings(device="cpu")

        input_pdf = tmp_path / "paper.pdf"
        input_pdf.write_text("fake pdf")

        def side_effect(*args, **kwargs):
            output_dir = Path(args[0][3])
            marker_dir = output_dir / "paper"
            marker_dir.mkdir(parents=True, exist_ok=True)
            (marker_dir / "paper.md").write_text("# Paper")
            (marker_dir / "_page_0.jpeg").write_text("fake image")
            return Mock(returncode=0, stdout="", stderr="")

        mock_run.side_effect = side_effect

        output_md = tmp_path / "paper" / "paper.md"
        result = convert_pdf(input_pdf, output_md, settings)

        assert result == output_md
        assets_dir = tmp_path / "paper" / "assets"
        assert assets_dir.exists()
        assert (assets_dir / "_page_0.jpeg").exists()


class TestBuildLlmArgs:
    def test_returns_args_when_enabled_with_key(self):
        settings = Settings(
            use_llm=True,
            llm_api_key="sk-test",
            llm_base_url="https://test.com",
            llm_model="test-model",
        )
        args = build_llm_args(settings)
        assert "--llm_service" in args
        assert "marker.services.openai.OpenAIService" in args
        assert "--openai_api_key" in args
        assert "sk-test" in args
        assert "--openai_base_url" in args
        assert "https://test.com" in args
        assert "--openai_model" in args
        assert "test-model" in args

    def test_returns_empty_when_disabled(self):
        settings = Settings(use_llm=False, llm_api_key="sk-test")
        assert build_llm_args(settings) == []

    def test_returns_empty_when_no_api_key(self):
        settings = Settings(use_llm=True, llm_api_key=None)
        assert build_llm_args(settings) == []


class TestSanitizeError:
    def test_masks_api_keys(self):
        msg = "Error: OPENAI_API_KEY=sk-abc123def456ghi789 failed"
        assert "sk-abc123def456ghi789" not in _sanitize_error(msg)
        assert "***" in _sanitize_error(msg)

    def test_preserves_non_key_content(self):
        msg = "CUDA out of memory at line 42"
        assert _sanitize_error(msg) == msg

    def test_masks_multiple_keys(self):
        msg = "key1=sk-aaa111bbb222 key2=sk-ccc333ddd444"
        result = _sanitize_error(msg)
        assert "sk-aaa111bbb222" not in result
        assert "sk-ccc333ddd444" not in result
