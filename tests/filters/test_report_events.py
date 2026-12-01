import sys
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from opensmtpd_filters.filter_engine import Event, FilterEngineException, Stream
from opensmtpd_filters.report_events import ReportEventsFilter, main


class TestReportEventsFilter:
    """ Tests for the class ``ReportEventsFilter``. """
    
    @patch("opensmtpd_filters.report_events.FilterEngine")
    @patch("builtins.open")
    @patch("sys.stderr")
    def test_when_filter_started_then_registers_all_events(self, mocked_stderr: Mock, mocked_open: Mock,
            mocked_filter_engine: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(sys, "argv", ["filter-report-events"])
        engine = Mock()
        output = StringIO()
        mocked_filter_engine.return_value = engine
        mocked_open.return_value = output
        mocked_stderr.fileno.return_value = 2
        
        ReportEventsFilter().filter()
        
        mocked_open.assert_called_once_with(2, "at", 1, "utf8")
        registered_events = {(call.args[0], call.args[1]) for call in engine.register_processor.call_args_list}
        expected_events = {
            (stream, event)
            for stream in (Stream.REPORT, Stream.FILTER)
            for event in Event.all_events(stream)
        }
        assert registered_events == expected_events
        engine.filter_loop.assert_called_once()
    
    @patch("opensmtpd_filters.report_events.FilterEngine")
    @patch("builtins.open")
    @patch("sys.stderr")
    def test_when_file_not_given_then_prints_report_events_to_stderr(self, mocked_stderr: Mock, mocked_open: Mock,
            mocked_filter_engine: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(sys, "argv", ["filter-report-events"])
        engine = Mock()
        output = StringIO()
        mocked_filter_engine.return_value = engine
        mocked_open.return_value = output
        mocked_stderr.fileno.return_value = 2
        
        ReportEventsFilter().filter()
        processor = next(
            call.args[2]
            for call in engine.register_processor.call_args_list
            if call.args[:2] == (Stream.REPORT, Event.LINK_CONNECT)
        )
        processor("session-id", "localhost", "pass", "127.0.0.1", "127.0.0.1:25")
        
        assert "report|link-connect|session-id|" in output.getvalue()
        assert "localhost" in output.getvalue()
    
    @patch("opensmtpd_filters.report_events.FilterEngine")
    @patch("sys.stderr")
    def test_when_file_given_then_appends_events_to_file(self, mocked_stderr: Mock, mocked_filter_engine: Mock,
            tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        output_path = tmp_path / "events.log"
        output_path.write_text("existing contents\n", encoding="utf-8")
        engine = Mock()
        
        def emit_event() -> None:
            processor = next(
                call.args[2]
                for call in engine.register_processor.call_args_list
                if call.args[:2] == (Stream.REPORT, Event.LINK_CONNECT)
            )
            processor("session-id", "localhost", "pass", "127.0.0.1", "127.0.0.1:25")
        
        engine.filter_loop.side_effect = emit_event
        report_events_filter = ReportEventsFilter()
        monkeypatch.setattr(sys, "argv", ["filter-report-events", "--output", str(output_path)])
        mocked_filter_engine.return_value = engine
        
        report_events_filter.filter()
        
        mocked_stderr.fileno.assert_not_called()
        report_events_filter._channel_out.close()
        
        contents = output_path.read_text(encoding="utf-8")
        assert contents.startswith("existing contents\n")
        assert "report|link-connect|session-id|" in contents
    
    def test_when_filter_event_then_proceeds(self) -> None:
        output = StringIO()
        report_events_filter = ReportEventsFilter()
        report_events_filter._channel_out = output
        
        result = report_events_filter._handle_event(Stream.FILTER, Event.MAIL_FROM, "session-id", "sender@example.com")
        
        assert result == "proceed"
        assert "filter|mail-from|session-id|" in output.getvalue()
    
    def test_when_data_line_event_then_forwards_line(self) -> None:
        output = StringIO()
        forwarded_lines: list[str] = []
        report_events_filter = ReportEventsFilter()
        report_events_filter._channel_out = output
        
        result = report_events_filter._handle_event(Stream.FILTER, Event.DATA_LINE, "session-id", "Subject: example",
                forwarded_lines.append)
        
        assert result is None
        assert forwarded_lines == ["Subject: example"]
        assert "filter|data-line|session-id|" in output.getvalue()
        assert "Subject: example" in output.getvalue()
    
    @patch("opensmtpd_filters.report_events.FilterEngine", side_effect=ValueError("invalid setup"))
    @patch("builtins.open", return_value=StringIO())
    @patch("sys.stderr")
    def test_when_engine_setup_fails_then_raises_filter_engine_exception(self, mocked_stderr: Mock, mocked_open: Mock,
            mocked_filter_engine: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(sys, "argv", ["filter-report-events"])
        mocked_stderr.fileno.return_value = 2
        
        report_events_filter = ReportEventsFilter()
        with pytest.raises(FilterEngineException) as exception:
            report_events_filter.filter()
        
        assert isinstance(exception.value.__cause__, ValueError)


    @patch("opensmtpd_filters.report_events.FilterEngine")
    @patch("builtins.open", side_effect=OSError("cannot open output"))
    def test_when_output_file_cannot_be_opened_then_raises_filter_engine_exception(self, mocked_open: Mock,
            mocked_filter_engine: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(sys, "argv", ["filter-report-events", "--output", "events.log"])
        engine = Mock()
        mocked_filter_engine.return_value = engine
        
        report_events_filter = ReportEventsFilter()
        with pytest.raises(FilterEngineException) as exception:
            report_events_filter.filter()
        
        assert isinstance(exception.value.__cause__, OSError)
        mocked_open.assert_called_once_with("events.log", "at", 1, "utf8")
        mocked_filter_engine.assert_not_called()
    
    def test_when_data_line_forwarding_fails_then_raises_filter_engine_exception(self) -> None:
        report_events_filter = ReportEventsFilter()
        report_events_filter._channel_out = StringIO()
        
        def fail_to_forward(_line: str) -> None:
            raise OSError("forwarding failed")
        
        with pytest.raises(FilterEngineException) as exception:
            report_events_filter._handle_event(Stream.FILTER, Event.DATA_LINE, "session-id", "Subject: example",
                    fail_to_forward)
        
        assert isinstance(exception.value.__cause__, OSError)
    
    def test_when_output_is_closed_then_raises_filter_engine_exception(self) -> None:
        output = StringIO()
        output.close()
        report_events_filter = ReportEventsFilter()
        report_events_filter._channel_out = output
        
        with pytest.raises(FilterEngineException) as exception:
            report_events_filter._handle_event(Stream.REPORT, Event.LINK_CONNECT, "session-id")
        
        assert isinstance(exception.value.__cause__, ValueError)


class TestReportEventsMain:
    """ Tests for the module-level ``main`` entry point. """

    @patch("opensmtpd_filters.report_events.ReportEventsFilter")
    def test_when_main_called_then_runs_filter(self, mocked_filter: Mock) -> None:
        main()

        mocked_filter.return_value.filter.assert_called_once_with()
