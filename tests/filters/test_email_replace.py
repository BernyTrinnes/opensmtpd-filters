import argparse
import sys
from unittest.mock import Mock, patch

import pytest

from opensmtpd_filters.email_replace import _EMAIL_RE, EmailReplaceFilter, main


class TestEmailReplaceFilterParseReplacements:
    """ Tests for the class ``EmailReplaceFilter``, static method ``parse_replacements``. """
    
    @pytest.mark.parametrize("input_values", [
        None, []
    ])
    def test_when_empty_input_then_empty_dict(self, input_values: list[str] | None) -> None:
        assert EmailReplaceFilter.parse_replacements(input_values) == {}
    
    @pytest.mark.parametrize("input_values, expected", [
        (["old@example.com:new@example.com"], {"old@example.com": "new@example.com"}),
        (["a@x.com:b@x.com", "c@y.com:d@y.com"], {"a@x.com": "b@x.com", "c@y.com": "d@y.com"}),
        (["me@localhost:you@localhost"], {"me@localhost": "you@localhost"}),
        (["user@127.0.0.1:admin@192.168.1.1"], {"user@127.0.0.1": "admin@192.168.1.1"}),
        (["user+tag@example.com:plain@example.com"], {"user+tag@example.com": "plain@example.com"}),
        (["*:new@example.com"], {"*": "new@example.com"}),
        (["me@localhost:you@localhost", "admin@127.0.0.1:root@192.168.0.1"], {
            "me@localhost": "you@localhost",
            "admin@127.0.0.1": "root@192.168.0.1",
        }),
    ])
    def test_when_valid_input_then_parsed(self, input_values: list[str], expected: dict[str, str]) -> None:
        assert EmailReplaceFilter.parse_replacements(input_values) == expected
    
    @pytest.mark.parametrize("input_values", [
        ["old@example.com:new:extra@example.com"],                      # colon in new
        ["old@example.com"],                                            # missing colon
        ["valid:replacement", "invalid_no_colon"],                      # second value missing colon
        ["old:new@example.com"],                                        # old not email
        ["old2@example.com:new"],                                       # new not email
        ["notanemail:new@example.com"],                                 # old missing @
        ["old@example.com:whatever"],                                   # new missing @
        ["invalid:also_invalid"],                                       # both invalid
        ["@example.com:new@example.com"],                               # empty local part
        ["old@example.com:user@"],                                      # empty domain
        ["old@example.com:*"],                                          # wildcard as new
        ["valid@example.com:ok@example.com", "invalid:new@example.com"] # second entry invalid
    ])
    def test_when_invalid_input_then_system_exit(self, input_values: list[str]) -> None:
        with pytest.raises(SystemExit) as context:
            EmailReplaceFilter.parse_replacements(input_values)
        
        assert isinstance(context.value, SystemExit)
        assert str(context.value) == "2"


class TestEmailReplaceFilterReplaceAddress:
    """ Tests for the class ``EmailReplaceFilter``, method ``_replace_address``. """
    
    @pytest.mark.parametrize("mapping, address, expected", [
        ({"old@example.com": "new@example.com"}, "old@example.com", "new@example.com"),
        ({"old@example.com": "new@example.com"}, "other@example.com", "other@example.com"),
        ({}, "any@example.com", "any@example.com"),
    ])
    def test_when_replace_address_then_address_replaced(self, mapping: dict[str, str], address: str,
            expected: str) -> None:
        assert EmailReplaceFilter()._replace_address(mapping, address) == expected
    
    def test_when_wildcard_present_and_no_explicit_match_then_replaced(self) -> None:
        mapping = {"*": "catchall@example.com"}
        
        assert EmailReplaceFilter()._replace_address(mapping, "anyone@example.com") == "catchall@example.com"
    
    def test_when_wildcard_and_explicit_match_then_explicit_takes_precedence(self) -> None:
        mapping = {"*": "catchall@example.com", "specific@example.com": "target@example.com"}
        email_replace_filter = EmailReplaceFilter()
        
        assert email_replace_filter._replace_address(mapping, "specific@example.com") == "target@example.com"
        assert email_replace_filter._replace_address(mapping, "other@example.com") == "catchall@example.com"
    
    def test_when_multiple_values_with_wildcard_then_explicit_matches_and_fallback(self) -> None:
        mapping = {
            "specific1@example.com": "target1@example.com",
            "specific2@example.com": "target2@example.com",
            "*": "catchall@example.com",
        }
        email_replace_filter = EmailReplaceFilter()
        
        # Explicit matches use their specific replacements
        assert email_replace_filter._replace_address(mapping, "specific1@example.com") == "target1@example.com"
        assert email_replace_filter._replace_address(mapping, "specific2@example.com") == "target2@example.com"
        # Non-matching addresses fall back to the wildcard
        assert email_replace_filter._replace_address(mapping, "unknown@example.com") == "catchall@example.com"
        assert email_replace_filter._replace_address(mapping, "another@example.com") == "catchall@example.com"


def _build_filter_with_from(addresses: list[str]) -> EmailReplaceFilter:
    """
    Create an ``EmailReplaceFilter`` instance with the given ``--from`` values.
    
    :param addresses: The email addresses for the ``--from`` argument.
    :type addresses: list[str]
    :rtype: EmailReplaceFilter
    """
    
    argv = ["email_replace"]
    if addresses:
        argv.extend(["--from"] + addresses)
    
    parser = argparse.ArgumentParser()
    parser.add_argument("--from", dest="from_replacements", nargs="*")
    parser.add_argument("--to", dest="to_replacements", nargs="*")
    args = parser.parse_args(argv[1:])
    
    email_replace_filter = EmailReplaceFilter()
    email_replace_filter._from_mapping = EmailReplaceFilter.parse_replacements(args.from_replacements)
    email_replace_filter._to_mapping = EmailReplaceFilter.parse_replacements(args.to_replacements)
    return email_replace_filter


def _build_filter_with_to(addresses: list[str]) -> EmailReplaceFilter:
    """
    Create an ``EmailReplaceFilter`` instance with the given ``--to`` values.
    
    :param addresses: The email addresses for the ``--to`` argument.
    :type addresses: list[str]
    :rtype: EmailReplaceFilter
    """
    
    argv = ["email_replace"]
    if addresses:
        argv.extend(["--to"] + addresses)
    
    parser = argparse.ArgumentParser()
    parser.add_argument("--from", dest="from_replacements", nargs="*")
    parser.add_argument("--to", dest="to_replacements", nargs="*")
    args = parser.parse_args(argv[1:])
    
    email_replace_filter = EmailReplaceFilter()
    email_replace_filter._from_mapping = EmailReplaceFilter.parse_replacements(args.from_replacements)
    email_replace_filter._to_mapping = EmailReplaceFilter.parse_replacements(args.to_replacements)
    return email_replace_filter


class TestEmailReplaceFilterHandleMailFrom:
    """ Tests for the class ``EmailReplaceFilter``, method ``_handle_mail_from``. """
    
    def test_when_sender_matches_then_rewrite(self) -> None:
        email_replace_filter = _build_filter_with_from(["sender@example.com:replaced@example.com"])
        
        result = email_replace_filter._handle_mail_from("session-id", "sender@example.com")
        
        assert result == "rewrite|replaced@example.com"
    
    def test_when_sender_does_not_match_then_proceed(self) -> None:
        email_replace_filter = _build_filter_with_from(["other@example.com:replaced@example.com"])
        
        result = email_replace_filter._handle_mail_from("session-id", "sender@example.com")
        
        assert result == "proceed"
    
    def test_when_empty_mapping_then_proceed(self) -> None:
        email_replace_filter = EmailReplaceFilter()
        email_replace_filter._from_mapping = {}
        
        result = email_replace_filter._handle_mail_from("session-id", "sender@example.com")
        
        assert result == "proceed"
    
    def test_when_wildcard_configured_then_replaces_all(self) -> None:
        email_replace_filter = _build_filter_with_from(["*:catchall@example.com"])
        
        result = email_replace_filter._handle_mail_from("session-id", "anyone@example.com")
        
        assert result == "rewrite|catchall@example.com"
    
    def test_when_multiple_values_with_wildcard_then_explicit_matches_and_fallback(self) -> None:
        email_replace_filter = _build_filter_with_from([
            "specific1@example.com:target1@example.com",
            "specific2@example.com:target2@example.com",
            "*:catchall@example.com",
        ])
        
        # Explicit match uses specific replacement
        assert email_replace_filter._handle_mail_from("s", "specific1@example.com") == "rewrite|target1@example.com"
        assert email_replace_filter._handle_mail_from("s", "specific2@example.com") == "rewrite|target2@example.com"
        # Non-matching addresses fall back to wildcard
        assert email_replace_filter._handle_mail_from("s", "unknown@example.com") == "rewrite|catchall@example.com"


class TestEmailReplaceFilterHandleRcptTo:
    """ Tests for the class ``EmailReplaceFilter``, method ``_handle_rcpt_to``. """
    
    def test_when_recipient_matches_then_rewrite(self) -> None:
        email_replace_filter = _build_filter_with_to(["dest@example.com:target@example.com"])
        
        result = email_replace_filter._handle_rcpt_to("session-id", "dest@example.com")
        
        assert result == "rewrite|target@example.com"
    
    def test_when_recipient_does_not_match_then_proceed(self) -> None:
        email_replace_filter = _build_filter_with_to(["other@example.com:target@example.com"])
        
        result = email_replace_filter._handle_rcpt_to("session-id", "dest@example.com")
        
        assert result == "proceed"
    
    def test_when_empty_mapping_then_proceed(self) -> None:
        email_replace_filter = EmailReplaceFilter()
        email_replace_filter._to_mapping = {}
        
        result = email_replace_filter._handle_rcpt_to("session-id", "dest@example.com")
        
        assert result == "proceed"
    
    def test_when_wildcard_configured_then_replaces_all(self) -> None:
        email_replace_filter = _build_filter_with_to(["*:catchall@example.com"])
        
        result = email_replace_filter._handle_rcpt_to("session-id", "anyone@example.com")
        
        assert result == "rewrite|catchall@example.com"
    
    def test_when_multiple_values_with_wildcard_then_explicit_matches_and_fallback(self) -> None:
        email_replace_filter = _build_filter_with_to([
            "specific1@example.com:target1@example.com",
            "specific2@example.com:target2@example.com",
            "*:catchall@example.com",
        ])
        
        # Explicit match uses specific replacement
        assert email_replace_filter._handle_rcpt_to("s", "specific1@example.com") == "rewrite|target1@example.com"
        assert email_replace_filter._handle_rcpt_to("s", "specific2@example.com") == "rewrite|target2@example.com"
        # Non-matching addresses fall back to wildcard
        assert email_replace_filter._handle_rcpt_to("s", "unknown@example.com") == "rewrite|catchall@example.com"


class TestEmailReplaceFilterIsValidEmail:
    """ Tests for the email validation regex used by ``EmailReplaceFilter``. """
    
    @pytest.mark.parametrize("email, expected", [
        ("user@example.com", True),
        ("me@localhost", True),
        ("user@127.0.0.1", True),
        ("user+tag@example.com", True),
        ("user.name@example.com", True),
        ("user_name@example.com", True),
        ("user%list@example.com", True),
        ("a@b", True),
        ("user-name@example-domain.com", True),
        ("user@example.co.uk", True),
    ])
    def test_when_valid_email_then_matches(self, email: str, expected: bool) -> None:
        assert bool(_EMAIL_RE.match(email)) == expected
    
    @pytest.mark.parametrize("email, expected", [
        ("user@[127.0.0.1]", False),       # IP-literal brackets not supported
        ("user@例え.jp", False),            # Unicode domain not supported
        ("user+tag@例え.com", False),       # Unicode domain not supported
        ("@example.com", False),            # Empty local part
        ("user@", False),                   # Empty domain
        ("user", False),                    # Missing @
        ("", False),                        # Empty string
        ("user name@example.com", False),   # Space in local part
        ("user@exam ple.com", False),       # Space in domain
    ])
    def test_when_invalid_email_then_does_not_match(self, email: str, expected: bool) -> None:
        assert bool(_EMAIL_RE.match(email)) == expected
    
    def test_when_very_long_local_part_then_matches(self) -> None:
        # RFC 5321 allows up to 64 octets in the local part
        long_local = "a" * 64
        email = f"{long_local}@example.com"
        
        assert bool(_EMAIL_RE.match(email)) is True
    
    def test_when_very_long_domain_then_matches(self) -> None:
        # RFC 1035 allows up to 255 characters in a domain name
        long_domain = "a" * 253 + ".com"
        email = f"user@{long_domain}"
        
        assert bool(_EMAIL_RE.match(email)) is True


class TestEmailReplaceFilterFilter:
    """ Tests for the class ``EmailReplaceFilter``, method ``filter``. """
    
    def test_when_no_arguments_then_exit(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(sys, "argv", ["email_replace"])
        
        email_replace_filter = EmailReplaceFilter()
        with pytest.raises(SystemExit) as context:
            email_replace_filter.filter()
        
        assert isinstance(context.value, SystemExit)
        assert str(context.value) == "1", f"Expected exit code 1, got {str(context.value)}"


class TestEmailReplaceMain:
    """ Tests for the module-level ``main`` entry point. """
    
    @patch("opensmtpd_filters.email_replace.EmailReplaceFilter")
    def test_when_main_called_then_runs_filter(self, mocked_filter: Mock) -> None:
        main()
        
        mocked_filter.return_value.filter.assert_called_once_with()
