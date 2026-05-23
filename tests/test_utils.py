from pathlib import Path

from pdf2md.utils import ensure_dir, get_assets_dir, get_output_path


class TestGetOutputPath:
    def test_default_output_path(self):
        result = get_output_path(Path("/docs/paper.pdf"))
        assert result == Path("/docs/paper/paper.md")

    def test_default_output_path_with_spaces(self):
        result = get_output_path(Path("/docs/my paper.pdf"))
        assert result == Path("/docs/my paper/my paper.md")

    def test_custom_output_file_path(self):
        result = get_output_path(Path("/docs/paper.pdf"), Path("/output/result.md"))
        assert result == Path("/output/result.md")

    def test_custom_output_directory(self):
        result = get_output_path(Path("/docs/paper.pdf"), Path("/output"))
        assert result == Path("/output/paper/paper.md")


class TestGetAssetsDir:
    def test_assets_dir_from_output_md(self):
        result = get_assets_dir(Path("/docs/paper/paper.md"))
        assert result == Path("/docs/paper/assets")

    def test_assets_dir_from_custom_output(self):
        result = get_assets_dir(Path("/output/result.md"))
        assert result == Path("/output/assets")


class TestEnsureDir:
    def test_creates_directory(self, tmp_path):
        target = tmp_path / "new" / "nested" / "dir"
        ensure_dir(target)
        assert target.exists()
        assert target.is_dir()

    def test_no_error_if_exists(self, tmp_path):
        target = tmp_path / "existing"
        target.mkdir()
        ensure_dir(target)  # Should not raise
        assert target.exists()
