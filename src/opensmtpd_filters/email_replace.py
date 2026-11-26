import argparse
import re
import sys
from typing import Any

from opensmtpd_filters.filter_engine import Decision, Event, FilterEngine, Stream


# A simple email pattern: local@domain where local allows common RFC characters and domain
# allows letters, digits, dots, hyphens, and brackets (for IP literals like [127.0.0.1]).
# This accepts "me@localhost", "user@127.0.0.1", "user+tag@example.com", etc.
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+$")


class EmailReplaceFilter:
    # pylint: disable=line-too-long
    """
    Email address replacement filter for OpenSMTPD.
    
    This filter replaces the envelope sender (MAIL FROM) and/or recipient (RCPT TO) addresses with configured
    replacement values. Supports exact matches (``old:new``) and wildcards (``*:new``) where ``*:new`` replaces
    **any** address with the specified new value.
    
    Usage examples for `smtpd.conf`::
        
        # Replace a specific sender address
        filter "email_replace" proc-exec "filter-email-replace --from old@example.com:new@example.com"
        
        # Replace a specific recipient address
        filter "email_replace" proc-exec "filter-email-replace --to old@example.com:new@example.com"
        
        # Replace both sender and recipient
        filter "email_replace" proc-exec "filter-email-replace --from old@example.com:new@example.com --to dest@example.com:target@example.com"
        
        # Replace all sender addresses with a wildcard
        filter "email_replace" proc-exec "filter-email-replace --from *:new@example.com"
        
        # Replace multiple recipient addresses
        filter "email_replace" proc-exec "filter-email-replace --to old1@example.com:new1@example.com old2@example.com:new2@example.com old3@example.com:new1@example.com"
    """
    # pylint: enable=line-too-long
    
    _WILDCARD = "*"
    _from_mapping: dict[str, str]
    _to_mapping: dict[str, str]
    
    def filter(self) -> None:
        """
        Entry point for this OpenSMTPD filter: parse arguments, store mappings, and run the filter loop.
        
        Parses command-line arguments for ``--from`` and ``--to`` replacements, registers the corresponding
        handlers with the filter engine, and starts the endless filter loop.
        
        :raises SystemExit: If no valid ``--from`` or ``--to`` arguments are provided (exits with code 1),
          or if any replacement value has an invalid format (exits with code 2).
        :raises FilterEngineException: If registering processors or receiving data during the filter loop fails.
        """
        
        parser = argparse.ArgumentParser(description="Replace envelope sender/recipient addresses in OpenSMTPD.")
        parser.add_argument("--from", dest="from_replacements", nargs="*", metavar="OLD:NEW",
            help="Replace sender address OLD with NEW (may be repeated). Use '*:NEW' to replace all senders.")
        parser.add_argument("--to", dest="to_replacements", nargs="*", metavar="OLD:NEW",
            help="Replace recipient address OLD with NEW (may be repeated). Use '*:NEW' to replace all recipients.")
        args = parser.parse_args()
        
        self._from_mapping = EmailReplaceFilter.parse_replacements(args.from_replacements)
        self._to_mapping = EmailReplaceFilter.parse_replacements(args.to_replacements)
        
        if not self._from_mapping and not self._to_mapping:
            parser.print_help()
            sys.exit(1)
        
        engine = FilterEngine()
        if self._from_mapping:
            engine.register_processor(Stream.FILTER, Event.MAIL_FROM, self._handle_mail_from)
        if self._to_mapping:
            engine.register_processor(Stream.FILTER, Event.RCPT_TO, self._handle_rcpt_to)
        engine.filter_loop()
    
    @staticmethod
    def parse_replacements(values: list[str] | None) -> dict[str, str]:
        """
        Parse a list of ``old:new`` email addresses into a mapping dictionary.
        
        :param values: List of ``old:new`` replacement pairs, or ``None``.
        :type values: list[str] | None
        :return: A dictionary mapping original email addresses to replacement email addresses, an empty dictionary if
          ``args_values`` is ``None``.
        :rtype: dict[str, str]
        :raises SystemExit: If any entry is missing the required ``old:new`` colon separator or if
          either ``old`` (unless ``*``) or ``new`` is not a valid email address.
        """
        
        if not values:
            return {}
        
        replacements: dict[str, str] = {}
        for entry in values:
            if ":" not in entry:
                argparse.ArgumentParser().error(f"Invalid replacement format: '{entry}'. Expected 'OLD:NEW'.")
            old, new = entry.split(":", 1)
            
            # Validate the "old" address (wildcard "*" is allowed)
            if old != EmailReplaceFilter._WILDCARD and not bool(_EMAIL_RE.match(old)):
                argparse.ArgumentParser().error(f"Invalid email address: '{old}'. "
                                                f"Expected a valid email address or '*' for wildcard.")
            
            # Validate the "new" address (must be a valid email, wildcard not allowed as replacement target)
            if not bool(_EMAIL_RE.match(new)):
                argparse.ArgumentParser().error(f"Invalid email address: '{new}'. Expected a valid email address.")
            
            replacements[old] = new
        return replacements
    
    def _handle_mail_from(self, _session: Any, address: str) -> str:
        """
        OpenSMTPD filter callback for the ``mail-from`` phase.
        
        :param _session: The unused session context.
        :type _session: Any
        :param address: The envelope sender address.
        :type address: str
        :return: A ``proceed`` or ``rewrite|<new_address>`` decision string.
        :rtype: str
        """
        
        new_address = self._replace_address(self._from_mapping, address)
        if new_address != address:
            return Decision.decision(Decision.REWRITE, message=new_address)
        return Decision.decision(Decision.PROCEED)
    
    def _replace_address(self, mapping: dict[str, str], address: str) -> str:
        """
        Look up *address* in *mapping* and return the replacement, or the original address if no mapping exists.
        
        If the mapping contains a ``*`` key (wildcard), that value is used as the default replacement for any address
        not explicitly listed.
        
        :param mapping: The replacement mapping (original → replacement).
        :type mapping: dict[str, str]
        :param address: The envelope address to look up.
        :type address: str
        :return: The replacement address, or the original address unchanged.
        :rtype: str
        """
        
        return mapping.get(address, mapping.get(self._WILDCARD, address))
    
    def _handle_rcpt_to(self, _session: Any, address: str) -> str:
        """
        OpenSMTPD filter callback for the ``rcpt-to`` phase.
        
        :param _session: The unused session context.
        :type _session: Any
        :param address: The envelope recipient address.
        :type address: str
        :return: A ``proceed`` or ``rewrite|<new_address>`` decision string.
        :rtype: str
        """
        
        new_address = self._replace_address(self._to_mapping, address)
        if new_address != address:
            return Decision.decision(Decision.REWRITE, message=new_address)
        return Decision.decision(Decision.PROCEED)


def main() -> None:
    """Run the email replacement filter."""
    EmailReplaceFilter().filter()


if __name__ == "__main__":
    main()
