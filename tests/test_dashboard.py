"""Tests for the dashboard module - M5."""
import json
import tempfile
import unittest
from pathlib import Path
import sys
import subprocess
import os

from switchproof.dashboard import render_html, write_report, validate_public_schema
from switchproof.events import _canonical_json, _sha256_bytes


def _make_public_events():
    """Create valid switchproof-public-v1 data for testing."""
    events = [
        {
            "index": 1,
            "kind": "hook_SessionStart",
            "session_alias": "session-1",
            "model_alias": "model-1",
            "model_hint_source": "hook_payload_requested_model",
        },
        {
            "index": 2,
            "kind": "hook_UserPromptSubmit",
            "session_alias": "session-1",
        },
        {
            "index": 3,
            "kind": "code_tool_pre",
            "session_alias": "session-1",
            "tool_name": "Write",
            "target_in_scope": True,
        },
        {
            "index": 4,
            "kind": "code_tool_post",
            "session_alias": "session-1",
            "tool_name": "Write",
            "target_in_scope": True,
        },
        {
            "index": 5,
            "kind": "hook_PreModelSwitch",
            "session_alias": "session-1",
            "from_model_alias": "model-1",
            "to_model_alias": "model-2",
        },
        {
            "index": 6,
            "kind": "hook_PostModelSwitch",
            "session_alias": "session-1",
            "from_model_alias": "model-1",
            "to_model_alias": "model-2",
            "reported_upstream_alias": "upstream-1",
        },
        {
            "index": 7,
            "kind": "code_tool_pre",
            "session_alias": "session-1",
            "tool_name": "Edit",
            "target_in_scope": True,
        },
        {
            "index": 8,
            "kind": "code_tool_post",
            "session_alias": "session-1",
            "tool_name": "Edit",
            "target_in_scope": True,
        },
        {
            "index": 9,
            "kind": "test_run",
            "session_alias": "session-1",
            "test_process": "exit_zero",
        },
        {
            "index": 10,
            "kind": "hook_SessionEnd",
            "session_alias": "session-1",
        },
    ]
    return {
        "schema": "switchproof-public-v1",
        "source_chain_checked_locally": True,
        "upstream_independently_verified": False,
        "events": events,
    }


class DashboardTests(unittest.TestCase):
    """Tests for dashboard generation."""

    def setUp(self):
        """Create synthetic public events for testing."""
        self.public_data = _make_public_events()

    def test_validate_public_schema_valid(self):
        """Synthetic: validate_public_schema accepts valid data."""
        validate_public_schema(self.public_data)

    def test_validate_public_schema_missing_schema(self):
        """Synthetic: validate_public_schema rejects missing schema."""
        data = {"events": []}
        with self.assertRaises(ValueError) as ctx:
            validate_public_schema(data)
        self.assertIn("Schema must be", str(ctx.exception))

    def test_validate_public_schema_wrong_schema(self):
        """Synthetic: validate_public_schema rejects wrong schema."""
        data = {"schema": "wrong-schema", "events": []}
        with self.assertRaises(ValueError) as ctx:
            validate_public_schema(data)
        self.assertIn("Schema must be", str(ctx.exception))

    def test_validate_public_schema_missing_events(self):
        """Synthetic: validate_public_schema rejects missing events."""
        data = {"schema": "switchproof-public-v1"}
        with self.assertRaises(ValueError) as ctx:
            validate_public_schema(data)
        self.assertIn("'events' must be a list", str(ctx.exception))

    def test_validate_public_schema_invalid_event(self):
        """Synthetic: validate_public_schema rejects invalid event structure."""
        data = {**self.public_data, "events": [{"not_kind": "test"}]}
        with self.assertRaises(ValueError) as ctx:
            validate_public_schema(data)
        self.assertIn("missing 'kind' field", str(ctx.exception))

    def test_render_html_en(self):
        """Synthetic: render_html produces valid English HTML."""
        html = render_html(self.public_data, 'en')
        self.assertIn('<!doctype html>', html)
        self.assertIn('<html lang="en" data-theme="dark">', html)
        self.assertIn('SwitchProof Lab', html)
        self.assertIn('Visual continuity analysis', html)
        self.assertIn('Model Switch Timeline', html)
        self.assertIn('Evidence Explorer', html)
        self.assertIn('Session aliases', html)
        self.assertIn('Event Distribution', html)
        self.assertIn('Test Execution Results', html)
        self.assertIn('Continuity Indicators', html)
        self.assertNotIn('Continuity Score', html)
        self.assertIn('local report', html.lower())
        self.assertIn('synthetic demonstration dashboard', render_html(self.public_data, 'en', synthetic=True).lower())
        self.assertIn('id="en"', html)
        self.assertIn('id="it"', html)

    def test_render_html_it(self):
        """Synthetic: render_html produces valid Italian HTML."""
        html = render_html(self.public_data, 'it')
        self.assertIn('<!doctype html>', html)
        self.assertIn('<html lang="it" data-theme="dark">', html)
        self.assertIn('SwitchProof Lab', html)
        self.assertIn('Analisi visiva di continuità', html)
        self.assertIn('Timeline dei Cambi di Modello', html)
        self.assertIn('Esploratore di Evidenze', html)
        self.assertIn('Alias di sessione', html)
        self.assertIn('Distribuzione degli Eventi', html)
        self.assertIn('Esiti dell’esecuzione dei test', html)
        self.assertIn('Indicatori di Continuità', html)
        self.assertNotIn('Punteggio Continuità', html)
        self.assertIn('report locale', html.lower())
        self.assertIn('dashboard dimostrativa sintetica', render_html(self.public_data, 'it', synthetic=True).lower())
        self.assertIn('id="en"', html)
        self.assertIn('id="it"', html)

    def test_render_html_invalid_lang(self):
        """Synthetic: render_html rejects invalid language."""
        with self.assertRaises(ValueError) as ctx:
            render_html(self.public_data, 'fr')
        self.assertIn("Language must be en or it", str(ctx.exception))

    def test_write_report_creates_file(self):
        """Synthetic: write_report creates output file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / 'dashboard.html'
            write_report(out_path, self.public_data, 'en')
            self.assertTrue(out_path.exists())
            content = out_path.read_text(encoding='utf-8')
            self.assertIn('<!doctype html>', content)
            self.assertIn('<html lang="en" data-theme="dark">', content)

    def test_write_report_overwrite_protection(self):
        """Synthetic: write_report protects against overwrite by default."""
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / 'dashboard.html'
            write_report(out_path, self.public_data, 'en')
            with self.assertRaises(FileExistsError):
                write_report(out_path, self.public_data, 'en')

    def test_write_report_force_overwrite(self):
        """Synthetic: write_report allows overwrite with flag."""
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / 'dashboard.html'
            write_report(out_path, self.public_data, 'en')
            # This should work with overwrite=True
            write_report(out_path, self.public_data, 'en', overwrite=True)
            self.assertTrue(out_path.exists())

    def test_dashboard_contains_model_timeline(self):
        """Synthetic: dashboard contains model switch timeline."""
        html = render_html(self.public_data, 'en')
        # Check for timeline SVG
        self.assertIn('<svg', html)

    def test_dashboard_contains_event_table(self):
        """Synthetic: dashboard contains evidence explorer table."""
        html = render_html(self.public_data, 'en')
        self.assertIn('<table id="evidence"', html)
        self.assertIn('<thead>', html)
        self.assertIn('<tbody>', html)
        self.assertIn('Kind', html)
        self.assertIn('Session', html)

    def test_dashboard_contains_statistics(self):
        """Synthetic: dashboard contains session statistics."""
        html = render_html(self.public_data, 'en')
        self.assertIn('Events processed', html)
        self.assertIn('Session aliases', html)
        self.assertIn('Requested model aliases', html)
        self.assertIn('Test process success rate', html)

    def test_dashboard_xss_protection(self):
        """Synthetic: dashboard escapes HTML in event data."""
        data = {**self.public_data, "events": [{
            "index": 1, "kind": "hook_SessionStart",
            "session_alias": "session-<script>alert(1)</script>",
            "model_alias": "model-<img src=x onerror=alert(1)>",
        }]}
        with self.assertRaisesRegex(ValueError, 'invalid alias'):
            render_html(data, 'en')

    def test_dashboard_no_innerhtml(self):
        """Synthetic: dashboard doesn't use innerHTML for data."""
        html = render_html(self.public_data, 'en')
        # Check that data is not inserted via innerHTML
        self.assertNotIn('innerHTML', html)

    def test_dashboard_bilingual_toggle(self):
        """Synthetic: dashboard includes language toggle script."""
        html = render_html(self.public_data, 'en')
        self.assertIn('function setLanguage', html)
        self.assertIn('setLanguage(\'en\')', html)
        # Buttons for language switching
        self.assertIn('id="en"', html)
        self.assertIn('id="it"', html)

    def test_dashboard_dark_light_mode(self):
        """Synthetic: dashboard supports dark mode (CSS variables)."""
        html = render_html(self.public_data, 'en')
        # Check CSS uses variables for theming
        self.assertIn('--bg:', html)
        self.assertIn('--surface:', html)
        self.assertIn('--panel:', html)
        self.assertIn('--teal:', html)
        self.assertIn('data-theme="light"', html)
        self.assertIn('id="theme"', html)

    def test_dashboard_responsive(self):
        """Synthetic: dashboard includes responsive CSS."""
        html = render_html(self.public_data, 'en')
        self.assertIn('@media(max-width:750px)', html)
        self.assertIn('viewport', html)

    def test_cli_dashboard_command(self):
        """Synthetic: CLI dashboard command works."""
        with tempfile.TemporaryDirectory() as tmpdir:
            input_path = Path(tmpdir) / 'public.json'
            output_path = Path(tmpdir) / 'dashboard.html'

            with input_path.open('w') as f:
                json.dump(self.public_data, f)

            # Run CLI
            env = {**os.environ, 'PYTHONPATH': str(Path(__file__).resolve().parents[1] / 'src')}
            res = subprocess.run([
                sys.executable, '-m', 'switchproof', 'dashboard',
                '--input', str(input_path),
                '--out', str(output_path),
                '--lang', 'en'
            ], capture_output=True, text=True, env=env)

            self.assertEqual(res.returncode, 0, f"stderr: {res.stderr}")
            self.assertTrue(output_path.exists())
            self.assertIn('Dashboard generated', res.stdout)

    def test_cli_dashboard_italian(self):
        """Synthetic: CLI dashboard command supports Italian."""
        with tempfile.TemporaryDirectory() as tmpdir:
            input_path = Path(tmpdir) / 'public.json'
            output_path = Path(tmpdir) / 'dashboard.html'

            with input_path.open('w') as f:
                json.dump(self.public_data, f)

            env = {**os.environ, 'PYTHONPATH': str(Path(__file__).resolve().parents[1] / 'src')}
            res = subprocess.run([
                sys.executable, '-m', 'switchproof', 'dashboard',
                '--input', str(input_path),
                '--out', str(output_path),
                '--lang', 'it'
            ], capture_output=True, text=True, env=env)

            self.assertEqual(res.returncode, 0, f"stderr: {res.stderr}")
            self.assertTrue(output_path.exists())
            self.assertIn('Dashboard generata', res.stdout)

    def test_cli_dashboard_invalid_schema(self):
        """Synthetic: CLI dashboard rejects invalid schema."""
        with tempfile.TemporaryDirectory() as tmpdir:
            input_path = Path(tmpdir) / 'invalid.json'
            output_path = Path(tmpdir) / 'dashboard.html'

            with input_path.open('w') as f:
                json.dump({"schema": "wrong", "events": []}, f)

            env = {**os.environ, 'PYTHONPATH': str(Path(__file__).resolve().parents[1] / 'src')}
            res = subprocess.run([
                sys.executable, '-m', 'switchproof', 'dashboard',
                '--input', str(input_path),
                '--out', str(output_path),
                '--lang', 'en'
            ], capture_output=True, text=True, env=env)

            self.assertNotEqual(res.returncode, 0)
            self.assertIn('Error', res.stdout + res.stderr)


if __name__ == '__main__':
    unittest.main()