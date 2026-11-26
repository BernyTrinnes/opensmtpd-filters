import argparse
import sys
from functools import partial
from typing import Any, TextIO

from opensmtpd_filters.filter_engine import Decision, Event, FilterEngine, FilterEngineException, Stream


# pylint: disable=too-few-public-methods
class ReportEventsFilter:
    """ Log all OpenSMTPD report events and filter requests. """
    
    _channel_out: TextIO
    
    def filter(self) -> None:
        """
        Parse command-line arguments, configure event logging, and run the filter engine.
        
        :raises SystemExit: If command-line arguments are invalid.
        :raises FilterEngineException: If initialising the filter engine, registering processors, opening the output
          stream, or processing the protocol fails. The original exception is available as the cause.
        """
        parser = argparse.ArgumentParser(description="Log OpenSMTPD report events and filter requests.")
        parser.add_argument("--output", metavar="FILE", help="Write events to FILE instead of stderr.")
        args = parser.parse_args()
        
        try:
            self._channel_out = open(args.output if args.output else sys.stderr.fileno(), "at", 1, "utf8") # pylint: disable=consider-using-with
            
            engine = FilterEngine()
            for stream in (Stream.REPORT, Stream.FILTER):
                for event in Event.all_events(stream):
                    processor = partial(self._handle_event, stream, event)
                    engine.register_processor(stream, event, processor)
            engine.filter_loop()
        except Exception as exception:
            raise FilterEngineException from exception
    
    def _handle_event(self, stream: Stream, event: Event, session: Any, *arguments: Any) -> str | None:
        """
        Log an event and return the appropriate filter response.

        :param stream: The stream that received the event.
        :type stream: Stream
        :param event: The event to log.
        :type event: Event
        :param session: The event's session identifier or session context.
        :type session: Any
        :param arguments: Event-specific arguments; for ``data-line``, the data line followed by a callback used to
          forward it to OpenSMTPD.
        :type arguments: Any
        :return: ``proceed`` for filter events other than ``data-line``; otherwise ``None``.
        :rtype: str | None
        :raises FilterEngineException: If logging the event, forwarding a data line, or generating a filter response
          fails. The original exception is available as the cause.
        """
        
        try:
            event_arguments = arguments[:-1] if event == Event.DATA_LINE else arguments
            print(f"{stream}|{event}|{session}|{event_arguments}", file=self._channel_out)
            
            if event == Event.DATA_LINE:
                data_line, send_dataline = arguments
                send_dataline(data_line)
                return None
            if stream == Stream.FILTER:
                return Decision.decision(Decision.PROCEED)
            return None
        except Exception as exception:
            raise FilterEngineException from exception


def main() -> None:
    """Run the report events filter."""
    ReportEventsFilter().filter()


if __name__ == "__main__":
    main()
