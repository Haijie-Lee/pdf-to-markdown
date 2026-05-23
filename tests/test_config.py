from pathlib import Path
from unittest.mock import patch

import yaml

from pdf2md.config import Settings, get_config_path, load_config


class TestGetConfigPath:
    def test_returns_default_path(self):
        path = get_config_path()
        assert isinstance(path, Path)
        assert path.name == "config.yaml"
        assert ".pdf2md" in str(path)


class TestLoadConfig:
    def test_loads_from_yaml_file(self, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump({"device": "cuda", "force_ocr": True}))
        config = load_config(config_file)
        assert config["device"] == "cuda"
        assert config["force_ocr"] is True

    def test_returns_empty_dict_for_missing_file(self):
        config = load_config(Path("/nonexistent/config.yaml"))
        assert config == {}

    def test_returns_empty_dict_for_invalid_yaml(self, tmp_path):
        config_file = tmp_path / "config.yaml"
        config_file.write_text("not: valid: yaml: [")
        config = load_config(config_file)
        assert config == {}


class TestSettings:
    @patch("pdf2md.config.load_dotenv")
    def test_default_values(self, mock_load_dotenv):
        settings = Settings.from_sources()
        assert settings.device == "cpu"
        assert settings.force_ocr is False
        assert settings.use_llm is False
        assert settings.llm_api_key is None
        assert settings.llm_base_url == "https://api.minimaxi.com/v1"
        assert settings.llm_model == "MiniMax-M2.7"
        assert settings.output_format == "markdown"

    @patch("pdf2md.config.load_dotenv")
    def test_cli_args_override_defaults(self, mock_load_dotenv):
        settings = Settings.from_sources(cli_args={"device": "cuda", "force_ocr": True})
        assert settings.device == "cuda"
        assert settings.force_ocr is True

    @patch("pdf2md.config.load_dotenv")
    def test_env_vars_override_defaults(self, mock_load_dotenv, monkeypatch):
        monkeypatch.setenv("PDF2MD_DEVICE", "cuda")
        monkeypatch.setenv("PDF2MD_FORCE_OCR", "true")
        settings = Settings.from_sources()
        assert settings.device == "cuda"
        assert settings.force_ocr is True

    @patch("pdf2md.config.load_dotenv")
    def test_llm_settings_from_env(self, mock_load_dotenv, monkeypatch):
        monkeypatch.setenv("PDF2MD_LLM_API_KEY", "sk-test-key")
        monkeypatch.setenv("PDF2MD_LLM_BASE_URL", "https://custom.api.com")
        settings = Settings.from_sources()
        assert settings.llm_api_key == "sk-test-key"
        assert settings.llm_base_url == "https://custom.api.com"

    @patch("pdf2md.config.load_dotenv")
    def test_bool_parsing_from_string(self, mock_load_dotenv, monkeypatch):
        # Test truthy strings
        for truthy in ("true", "True", "1", "yes", "on"):
            monkeypatch.setenv("PDF2MD_FORCE_OCR", truthy)
            monkeypatch.setenv("PDF2MD_USE_LLM", truthy)
            monkeypatch.setenv("PDF2MD_REDO_INLINE_MATH", truthy)
            settings = Settings.from_sources()
            assert settings.force_ocr is True, f"failed for {truthy!r}"
            assert settings.use_llm is True, f"failed for {truthy!r}"
            assert settings.redo_inline_math is True, f"failed for {truthy!r}"

        # Test falsy strings
        for falsy in ("false", "False", "0", "no", "off"):
            monkeypatch.setenv("PDF2MD_FORCE_OCR", falsy)
            monkeypatch.setenv("PDF2MD_USE_LLM", falsy)
            monkeypatch.setenv("PDF2MD_REDO_INLINE_MATH", falsy)
            settings = Settings.from_sources()
            assert settings.force_ocr is False, f"failed for {falsy!r}"
            assert settings.use_llm is False, f"failed for {falsy!r}"
            assert settings.redo_inline_math is False, f"failed for {falsy!r}"

    @patch("pdf2md.config.load_dotenv")
    def test_from_sources_loads_config_file(self, mock_load_dotenv, tmp_path, monkeypatch):
        # Ensure env vars do not interfere
        monkeypatch.delenv("PDF2MD_DEVICE", raising=False)
        monkeypatch.delenv("PDF2MD_FORCE_OCR", raising=False)

        config_file = tmp_path / "config.yaml"
        config_file.write_text(
            yaml.dump({"device": "cuda", "force_ocr": True})
        )
        settings = Settings.from_sources(config_path=config_file)
        assert settings.device == "cuda"
        assert settings.force_ocr is True

    @patch("pdf2md.config.load_dotenv")
    def test_from_sources_flattens_nested_llm(self, mock_load_dotenv, tmp_path, monkeypatch):
        # Ensure env vars do not interfere
        monkeypatch.delenv("PDF2MD_LLM_API_KEY", raising=False)
        monkeypatch.delenv("PDF2MD_LLM_BASE_URL", raising=False)
        monkeypatch.delenv("PDF2MD_LLM_MODEL", raising=False)
        monkeypatch.delenv("PDF2MD_USE_LLM", raising=False)

        config_file = tmp_path / "config.yaml"
        config_file.write_text(
            yaml.dump({
                "llm": {
                    "api_key": "sk-file-key",
                    "base_url": "https://file.api.com",
                    "model": "file-model",
                    "enabled": True,
                }
            })
        )
        settings = Settings.from_sources(config_path=config_file)
        assert settings.llm_api_key == "sk-file-key"
        assert settings.llm_base_url == "https://file.api.com"
        assert settings.llm_model == "file-model"
        assert settings.use_llm is True

    @patch("pdf2md.config.load_dotenv")
    def test_from_sources_cli_args_override_config_file(
        self, mock_load_dotenv, tmp_path, monkeypatch
    ):
        # Ensure env vars do not interfere
        monkeypatch.delenv("PDF2MD_DEVICE", raising=False)

        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump({"device": "cuda"}))
        settings = Settings.from_sources(
            cli_args={"device": "mps"}, config_path=config_file
        )
        assert settings.device == "mps"

    @patch("pdf2md.config.load_dotenv")
    def test_from_sources_env_vars_override_config_file(
        self, mock_load_dotenv, tmp_path, monkeypatch
    ):
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump({"device": "cuda"}))
        monkeypatch.setenv("PDF2MD_DEVICE", "mps")
        settings = Settings.from_sources(config_path=config_file)
        assert settings.device == "mps"

    @patch("pdf2md.config.load_dotenv")
    def test_from_sources_cli_args_override_env_vars(self, mock_load_dotenv, tmp_path, monkeypatch):
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump({"device": "cuda"}))
        monkeypatch.setenv("PDF2MD_DEVICE", "mps")
        settings = Settings.from_sources(
            cli_args={"device": "cpu"}, config_path=config_file
        )
        assert settings.device == "cpu"
