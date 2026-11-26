import subprocess
import sys
import textwrap
from pathlib import Path

from opensmtpd_filters.filter_engine import FilterEngine


def _build_protocol_lines() -> list[str]:
    """ Build protocol configuration and report/filter events for the integration tests. """
    
    return [
        "config|smtpd-version|OpenSMTPD",
        "config|smtp-session-timeout|600",
        "config|subsystem|smtp-in",
        FilterEngine.CONFIGURATION_READY,
        "report|0.7|1577836800.000010|smtp-in|link-connect|session-id|localhost|pass|127.0.0.1:1234|127.0.0.1:25",
        "filter|0.7|1577836800.100000|smtp-in|mail-from|session-id|token|sender@example.com",
        "filter|0.7|1577836800.200000|smtp-in|data-line|session-id|token|Subject: example",
    ]


def _filter_script() -> str:
    """ Return a script that runs the filter and exits cleanly at end-of-input. """
    
    return textwrap.dedent('''\
        from opensmtpd_filters.filter_engine import FilterEngineException
        from opensmtpd_filters.report_events import ReportEventsFilter
        try:
            ReportEventsFilter().filter()
        except FilterEngineException:
            pass
    ''')


class TestReportEventsFilterIntegration:
    """ Integration tests that run ``ReportEventsFilter`` in a subprocess. """
    
    def test_when_file_given_then_logs_events_and_preserves_filter_behavior(self, tmp_path: Path) -> None:
        """ Verify events are written to the output file and filter responses still reach OpenSMTPD. """
        
        output_path = tmp_path / "events.log"
        output_path.write_text("existing contents\n", encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-c", _filter_script(), "--output", str(output_path)],
            input="\n".join(_build_protocol_lines()) + "\n",
            capture_output=True,
            text=True,
            timeout=10,
        )
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        output_lines = result.stdout.splitlines()
        register_lines = [line for line in output_lines if line.startswith("register|")]
        assert any("link-connect" in line for line in register_lines)
        assert any("mail-from" in line for line in register_lines)
        assert any("data-line" in line for line in register_lines)
        assert "filter-result|session-id|token|proceed" in output_lines
        assert "filter-dataline|session-id|token|Subject: example" in output_lines
        
        event_lines = output_path.read_text(encoding="utf-8").splitlines()
        assert event_lines[0] == "existing contents"
        assert any("report|link-connect|session-id|" in line for line in event_lines)
        assert any("filter|mail-from|session-id|" in line for line in event_lines)
        assert any("filter|data-line|session-id|" in line for line in event_lines)
    
    def test_when_file_not_given_then_logs_to_stderr(self) -> None:
        """ Verify events are written to stderr when no output file is configured. """
        
        protocol_lines = _build_protocol_lines()[:5]
        result = subprocess.run(
            [sys.executable, "-c", _filter_script()],
            input="\n".join(protocol_lines) + "\n",
            capture_output=True,
            text=True,
            timeout=10,
        )
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        assert "report|link-connect|session-id|" in result.stderr
