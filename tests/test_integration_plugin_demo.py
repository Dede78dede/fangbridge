"""Public demo plugin discovery checks."""
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
PLUGINS_DIR = ROOT / "plugins"
DEMO_PLUGIN_DIRS = sorted(path for path in PLUGINS_DIR.glob("demo_*") if path.is_dir())


class TestPluginDemo:
    def test_public_demo_plugins_exist(self):
        assert len(DEMO_PLUGIN_DIRS) >= 2

    def test_public_plugin_manifests_are_valid(self):
        manifests = [path / "plugin.json" for path in DEMO_PLUGIN_DIRS]
        assert len(manifests) >= 2
        for manifest in manifests:
            data = json.loads(manifest.read_text(encoding="utf-8"))
            assert isinstance(data.get("name"), str) and data["name"]
            assert isinstance(data.get("tools"), list) and data["tools"]

    def test_plugin_manager_discovers_public_demos(self, tmp_path, monkeypatch):
        import fangbridge.core.plugin_manager as plugin_manager

        synthetic_plugins = tmp_path / "plugins"
        for source in DEMO_PLUGIN_DIRS:
            destination = synthetic_plugins / source.name
            destination.mkdir(parents=True)
            shutil.copyfile(source / "plugin.json", destination / "plugin.json")
        monkeypatch.setattr(plugin_manager, "PLUGIN_DIR", str(synthetic_plugins))
        manager = plugin_manager.PluginManager()
        discovered = {plugin["name"] for plugin in manager.list_plugins()}
        expected = {
            json.loads((path / "plugin.json").read_text(encoding="utf-8"))["name"]
            for path in DEMO_PLUGIN_DIRS
        }
        assert expected <= discovered
