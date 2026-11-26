import subprocess
import sys
import textwrap

from opensmtpd_filters.filter_engine import FilterEngine


def _build_protocol_lines_with_mail_from(session_id: str, token: str, sender: str) -> list[str]:
    """
    Build protocol lines that simulate a mail-from filter event.
    
    Returns a list of lines:
     #. Config handshake ending with ``config|ready``,
     #. link-connect report,
     #. mail-from filter event with the given sender address.
    """
    
    return [
        # Config handshake
        "config|smtpd-version|OpenSMTPD",
        "config|smtp-session-timeout|600",
        "config|subsystem|smtp-in",
        FilterEngine.CONFIGURATION_READY,
        # link-connect report
        f"report|0.7|1577836800.000010|smtp-in|link-connect|{session_id}|localhost|pass|127.0.0.1:1234|127.0.0.1:25",
        # mail-from filter event
        f"filter|0.7|1577836800.100000|smtp-in|mail-from|{session_id}|{token}|{sender}"
    ]


def _build_protocol_lines_with_rcpt_to(session_id: str, token: str, recipient: str) -> list[str]:
    """
    Build protocol lines that simulate a rcpt-to filter event.
    
    Returns a list of lines:
     #. Config handshake ending with ``config|ready``,
     #. link-connect report,
     #. rcpt-to filter event with the given recipient address.
    """
    
    return [
        # Config handshake
        "config|smtpd-version|OpenSMTPD",
        "config|smtp-session-timeout|600",
        "config|subsystem|smtp-in",
        FilterEngine.CONFIGURATION_READY,
        # link-connect report
        f"report|0.7|1577836800.000010|smtp-in|link-connect|{session_id}|localhost|pass|127.0.0.1:1234|127.0.0.1:25",
        # rcpt-to filter event
        f"filter|0.7|1577836800.100000|smtp-in|rcpt-to|{session_id}|{token}|{recipient}"
    ]


def _build_protocol_lines_with_both(session_id: str, token: str, sender: str, recipient: str) -> list[str]:
    """
    Build protocol lines that simulate both mail-from and rcpt-to filter events.
    """
    
    return [
        # Config handshake
        "config|smtpd-version|OpenSMTPD",
        "config|smtp-session-timeout|600",
        "config|subsystem|smtp-in",
        FilterEngine.CONFIGURATION_READY,
        # link-connect report
        f"report|0.7|1577836800.000010|smtp-in|link-connect|"
        f"{session_id}|localhost|pass|127.0.0.1:1234|127.0.0.1:25",
        # mail-from filter event
        f"filter|0.7|1577836800.100000|smtp-in|mail-from|"
        f"{session_id}|{token}|{sender}",
        # rcpt-to filter event
        f"filter|0.7|1577836800.200000|smtp-in|rcpt-to|"
        f"{session_id}|{token}|{recipient}",
    ]


def _build_protocol_lines_with_multiple_rcpt_to(session_id: str, token: str, recipients: list[str]) -> list[str]:
    """
    Build protocol lines that simulate multiple rcpt-to filter events.
    
    Returns a list of lines with config handshake, link-connect report, and one rcpt-to filter event per recipient.
    """
    
    lines: list[str] = [
        # Config handshake
        "config|smtpd-version|OpenSMTPD",
        "config|smtp-session-timeout|600",
        "config|subsystem|smtp-in",
        FilterEngine.CONFIGURATION_READY,
        # link-connect report
        f"report|0.7|1577836800.000010|smtp-in|link-connect|{session_id}|localhost|pass|127.0.0.1:1234|127.0.0.1:25"
    ]
    for i, recipient in enumerate(recipients):
        microseconds = 100000 + i * 100000
        lines.append(f"filter|0.7|1577836800.{microseconds:06d}|smtp-in|rcpt-to|{session_id}|{token}|{recipient}")
    return lines


def _build_protocol_lines_with_multiple_mail_from(session_id: str, token: str, senders: list[str]) -> list[str]:
    """
    Build protocol lines that simulate multiple mail-from filter events.
    
    Returns a list of lines with config handshake, link-connect report, and one mail-from filter event per sender.
    """
    
    lines: list[str] = [
        # Config handshake
        "config|smtpd-version|OpenSMTPD",
        "config|smtp-session-timeout|600",
        "config|subsystem|smtp-in",
        FilterEngine.CONFIGURATION_READY,
        # link-connect report
        f"report|0.7|1577836800.000010|smtp-in|link-connect|{session_id}|localhost|pass|127.0.0.1:1234|127.0.0.1:25"
    ]
    for i, sender in enumerate(senders):
        microseconds = 100000 + i * 100000
        lines.append(f"filter|0.7|1577836800.{microseconds:06d}|smtp-in|mail-from|{session_id}|{token}|{sender}")
    return lines


def _build_protocol_lines_with_sender_and_multiple_rcpt_to(session_id: str, token: str, sender: str,
        recipients: list[str]) -> list[str]:
    """ Build protocol lines that simulate one mail-from followed by multiple rcpt-to events. """
    
    lines: list[str] = [
        # Config handshake
        "config|smtpd-version|OpenSMTPD",
        "config|smtp-session-timeout|600",
        "config|subsystem|smtp-in",
        FilterEngine.CONFIGURATION_READY,
        # link-connect report
        f"report|0.7|1577836800.000010|smtp-in|link-connect|{session_id}|localhost|pass|127.0.0.1:1234|127.0.0.1:25",
        # mail-from filter event
        f"filter|0.7|1577836800.100000|smtp-in|mail-from|{session_id}|{token}|{sender}",
    ]
    for i, recipient in enumerate(recipients):
        microseconds = 200000 + i * 100000
        lines.append(f"filter|0.7|1577836800.{microseconds:06d}|smtp-in|rcpt-to|{session_id}|{token}|{recipient}")
    return lines


class TestEmailReplaceFilterIntegration:
    """ Integration tests that run ``EmailReplaceFilter`` in a subprocess with real pipe-based I/O. """
    
    def test_when_sender_matches_then_rewrite_response(self) -> None:
        """ Verify a configured sender address is rewritten. """
        
        session_id = "sess-from-001"
        token = "tok-from-001"
        original_sender = "old@example.com"
        expected_replacement = "new@example.com"
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = ["email_replace_filter", "--from", "old@example.com:new@example.com"]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        protocol_lines = _build_protocol_lines_with_mail_from(session_id, token, original_sender)
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="\n".join(protocol_lines) + "\n", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        
        output_lines = result.stdout.strip().split("\n")
        
        # The engine should send register|ready after config handshake
        assert FilterEngine.ANSWER_REGISTER_READY in output_lines
        
        # Should register the mail-from handler
        register_lines = [l for l in output_lines if l.startswith("register|")]
        assert any("mail-from" in l for l in register_lines), f"Expected mail-from registration. Got: {register_lines}"
        
        # Extract filter-result responses
        filter_result_lines = [l for l in output_lines if l.startswith("filter-result|")]
        assert len(filter_result_lines) >= 1, f"No filter-result responses found. Output: {output_lines}"
        
        # The response should contain the rewrite decision with the new address
        last_result = filter_result_lines[-1]
        assert f"rewrite|{expected_replacement}" in last_result, \
            f"Expected rewrite with '{expected_replacement}', got '{last_result}'"
    
    def test_when_sender_does_not_match_then_proceed(self) -> None:
        """ Verify a sender without a configured replacement proceeds unchanged. """
        
        session_id = "sess-from-002"
        token = "tok-from-002"
        sender = "unmatched@example.com"
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = ["email_replace_filter", "--from", "old@example.com:new@example.com"]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        protocol_lines = _build_protocol_lines_with_mail_from(session_id, token, sender)
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="\n".join(protocol_lines) + "\n", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        
        output_lines = result.stdout.strip().split("\n")
        filter_result_lines = [l for l in output_lines if l.startswith("filter-result|")]
        assert len(filter_result_lines) >= 1
        
        last_result = filter_result_lines[-1]
        assert "proceed" in last_result, f"Expected 'proceed', got '{last_result}'"
    
    def test_when_recipient_matches_then_rewrite_response(self) -> None:
        """ Verify a configured recipient address is rewritten. """
        
        session_id = "sess-to-001"
        token = "tok-to-001"
        original_recipient = "dest@example.com"
        expected_replacement = "target@example.com"
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = ["email_replace_filter", "--to", "dest@example.com:target@example.com"]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        protocol_lines = _build_protocol_lines_with_rcpt_to(session_id, token, original_recipient)
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="\n".join(protocol_lines) + "\n", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        
        output_lines = result.stdout.strip().split("\n")
        
        # Should register the rcpt-to handler
        register_lines = [l for l in output_lines if l.startswith("register|")]
        assert any("rcpt-to" in l for l in register_lines), f"Expected rcpt-to registration. Got: {register_lines}"
        
        filter_result_lines = [l for l in output_lines if l.startswith("filter-result|")]
        assert len(filter_result_lines) >= 1
        
        last_result = filter_result_lines[-1]
        assert f"rewrite|{expected_replacement}" in last_result, \
            f"Expected rewrite with '{expected_replacement}', got '{last_result}'"
    
    def test_when_both_sender_and_recipient_match_then_both_rewritten(self) -> None:
        """ Verify matching sender and recipient addresses are both rewritten. """
        
        session_id = "sess-both-001"
        token = "tok-both-001"
        sender = "old@example.com"
        recipient = "dest@example.com"
        expected_sender_replacement = "new@example.com"
        expected_recipient_replacement = "target@example.com"
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = [
                "email_replace_filter",
                "--from", "old@example.com:new@example.com",
                "--to", "dest@example.com:target@example.com",
            ]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        protocol_lines = _build_protocol_lines_with_both(session_id, token, sender, recipient)
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="\n".join(protocol_lines) + "\n", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        
        output_lines = result.stdout.strip().split("\n")
        
        # Should register both handlers
        register_lines = [l for l in output_lines if l.startswith("register|")]
        assert any("mail-from" in l for l in register_lines), f"Expected mail-from registration. Got: {register_lines}"
        assert any("rcpt-to" in l for l in register_lines), f"Expected rcpt-to registration. Got: {register_lines}"
        
        # Should have two filter-result responses
        filter_result_lines = [l for l in output_lines if l.startswith("filter-result|")]
        assert len(filter_result_lines) >= 2, \
            f"Expected at least 2 filter-result responses, got {len(filter_result_lines)}. Output: {output_lines}"
        
        # First result is for mail-from
        first_result = filter_result_lines[-2]
        assert f"rewrite|{expected_sender_replacement}" in first_result, \
            f"Expected sender rewrite, got '{first_result}'"
        
        # Second result is for rcpt-to
        second_result = filter_result_lines[-1]
        assert f"rewrite|{expected_recipient_replacement}" in second_result, \
            f"Expected recipient rewrite, got '{second_result}'"
    
    def test_wildcard_sender_replaces_all_addresses(self) -> None:
        """ Verify a wildcard sender replacement applies to any sender. """
        
        session_id = "sess-wildcard-from-001"
        token = "tok-wildcard-from-001"
        sender = "anyone@anydomain.com"
        expected_replacement = "catchall@example.com"
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = ["email_replace_filter", "--from", "*:catchall@example.com"]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        protocol_lines = _build_protocol_lines_with_mail_from(session_id, token, sender)
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="\n".join(protocol_lines) + "\n", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        
        output_lines = result.stdout.strip().split("\n")
        
        # The engine should send register|ready after config handshake
        assert FilterEngine.ANSWER_REGISTER_READY in output_lines
        
        # Should register the mail-from handler
        register_lines = [l for l in output_lines if l.startswith("register|")]
        assert any("mail-from" in l for l in register_lines), f"Expected mail-from registration. Got: {register_lines}"
        
        # Extract filter-result responses
        filter_result_lines = [l for l in output_lines if l.startswith("filter-result|")]
        assert len(filter_result_lines) >= 1, f"No filter-result responses found. Output: {output_lines}"
        
        # The response should contain the rewrite decision with the wildcard replacement
        last_result = filter_result_lines[-1]
        assert f"rewrite|{expected_replacement}" in last_result, \
            f"Expected rewrite with '{expected_replacement}', got '{last_result}'"
    
    def test_wildcard_recipient_replaces_all_addresses(self) -> None:
        """ Verify a wildcard recipient replacement applies to any recipient. """
        
        session_id = "sess-wildcard-to-001"
        token = "tok-wildcard-to-001"
        recipient = "anyone@anydomain.com"
        expected_replacement = "catchall@example.com"
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = ["email_replace_filter", "--to", "*:catchall@example.com"]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        protocol_lines = _build_protocol_lines_with_rcpt_to(session_id, token, recipient)
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="\n".join(protocol_lines) + "\n", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        
        output_lines = result.stdout.strip().split("\n")
        
        # Should register the rcpt-to handler
        register_lines = [l for l in output_lines if l.startswith("register|")]
        assert any("rcpt-to" in l for l in register_lines), f"Expected rcpt-to registration. Got: {register_lines}"
        
        filter_result_lines = [l for l in output_lines if l.startswith("filter-result|")]
        assert len(filter_result_lines) >= 1
        
        last_result = filter_result_lines[-1]
        assert f"rewrite|{expected_replacement}" in last_result, \
            f"Expected rewrite with '{expected_replacement}', got '{last_result}'"
    
    def test_wildcard_both_sender_and_recipient(self) -> None:
        """ Verify wildcard replacements apply to both sender and recipient addresses. """
        
        session_id = "sess-wildcard-both-001"
        token = "tok-wildcard-both-001"
        sender = "random_sender@unknown.com"
        recipient = "random_recipient@unknown.com"
        expected_sender_replacement = "catchall_from@example.com"
        expected_recipient_replacement = "catchall_to@example.com"
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = [
                "email_replace_filter",
                "--from", "*:catchall_from@example.com",
                "--to", "*:catchall_to@example.com",
            ]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        protocol_lines = _build_protocol_lines_with_both(session_id, token, sender, recipient)
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="\n".join(protocol_lines) + "\n", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        
        output_lines = result.stdout.strip().split("\n")
        
        # Should register both handlers
        register_lines = [l for l in output_lines if l.startswith("register|")]
        assert any("mail-from" in l for l in register_lines), f"Expected mail-from registration. Got: {register_lines}"
        assert any("rcpt-to" in l for l in register_lines), f"Expected rcpt-to registration. Got: {register_lines}"
        
        # Should have two filter-result responses
        filter_result_lines = [l for l in output_lines if l.startswith("filter-result|")]
        assert len(filter_result_lines) >= 2, \
            f"Expected at least 2 filter-result responses, got {len(filter_result_lines)}. Output: {output_lines}"
        
        # First result is for mail-from
        first_result = filter_result_lines[-2]
        assert f"rewrite|{expected_sender_replacement}" in first_result, \
            f"Expected sender rewrite, got '{first_result}'"
        
        # Second result is for rcpt-to
        second_result = filter_result_lines[-1]
        assert f"rewrite|{expected_recipient_replacement}" in second_result, \
            f"Expected recipient rewrite, got '{second_result}'"
    
    def test_when_recipient_does_not_match_then_proceed(self) -> None:
        """ Verify a recipient without a configured replacement proceeds unchanged. """
        
        session_id = "sess-to-002"
        token = "tok-to-002"
        recipient = "unmatched@example.com"
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = ["email_replace_filter", "--to", "dest@example.com:target@example.com"]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        protocol_lines = _build_protocol_lines_with_rcpt_to(session_id, token, recipient)
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="\n".join(protocol_lines) + "\n", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        
        output_lines = result.stdout.strip().split("\n")
        filter_result_lines = [l for l in output_lines if l.startswith("filter-result|")]
        assert len(filter_result_lines) >= 1
        
        last_result = filter_result_lines[-1]
        assert "proceed" in last_result, f"Expected 'proceed', got '{last_result}'"
    
    def test_when_both_sender_and_recipient_do_not_match_then_both_proceed(self) -> None:
        """ Verify unmatched sender and recipient addresses both proceed unchanged. """
        
        session_id = "sess-both-002"
        token = "tok-both-002"
        sender = "unmatched_sender@example.com"
        recipient = "unmatched_recipient@example.com"
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = [
                "email_replace_filter",
                "--from", "old@example.com:new@example.com",
                "--to", "dest@example.com:target@example.com",
            ]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        protocol_lines = _build_protocol_lines_with_both(session_id, token, sender, recipient)
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="\n".join(protocol_lines) + "\n", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        
        output_lines = result.stdout.strip().split("\n")
        
        # Should register both handlers
        register_lines = [l for l in output_lines if l.startswith("register|")]
        assert any("mail-from" in l for l in register_lines), f"Expected mail-from registration. Got: {register_lines}"
        assert any("rcpt-to" in l for l in register_lines), f"Expected rcpt-to registration. Got: {register_lines}"
        
        # Should have two filter-result responses, both proceed
        filter_result_lines = [l for l in output_lines if l.startswith("filter-result|")]
        assert len(filter_result_lines) >= 2, \
            f"Expected at least 2 filter-result responses, got {len(filter_result_lines)}. Output: {output_lines}"
        
        # Both results should be "proceed"
        first_result = filter_result_lines[-2]
        assert "proceed" in first_result, f"Expected sender proceed, got '{first_result}'"
        
        second_result = filter_result_lines[-1]
        assert "proceed" in second_result, f"Expected recipient proceed, got '{second_result}'"
    
    def test_multiple_recipients_one_matches_then_only_match_rewritten(self) -> None:
        """ Verify only matching recipients are rewritten in a multi-recipient session. """
        
        session_id = "sess-multi-to-001"
        token = "tok-multi-to-001"
        recipients = [
            "dest1@example.com",  # matches
            "dest2@example.com",  # does not match
            "dest3@example.com",  # matches
        ]
        expected_dest1_replacement = "target1@example.com"
        expected_dest3_replacement = "target3@example.com"
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = [
                "email_replace_filter",
                "--to", "dest1@example.com:target1@example.com",
                "dest3@example.com:target3@example.com",
            ]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        protocol_lines = _build_protocol_lines_with_multiple_rcpt_to(session_id, token, recipients)
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="\n".join(protocol_lines) + "\n", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        
        output_lines = result.stdout.strip().split("\n")
        
        # Should register the rcpt-to handler
        register_lines = [l for l in output_lines if l.startswith("register|")]
        assert any("rcpt-to" in l for l in register_lines), f"Expected rcpt-to registration. Got: {register_lines}"
        
        # Should have three filter-result responses
        filter_result_lines = [l for l in output_lines if l.startswith("filter-result|")]
        assert len(filter_result_lines) >= 3, \
            f"Expected at least 3 filter-result responses, got {len(filter_result_lines)}. Output: {output_lines}"
        
        # First recipient matches -> rewrite
        first_result = filter_result_lines[-3]
        assert f"rewrite|{expected_dest1_replacement}" in first_result, f"Expected dest1 rewrite, got '{first_result}'"
        
        # Second recipient does not match -> proceed
        second_result = filter_result_lines[-2]
        assert "proceed" in second_result, f"Expected dest2 proceed, got '{second_result}'"
        
        # Third recipient matches -> rewrite
        third_result = filter_result_lines[-1]
        assert f"rewrite|{expected_dest3_replacement}" in third_result, f"Expected dest3 rewrite, got '{third_result}'"
    
    def test_multiple_recipients_none_match_then_all_proceed(self) -> None:
        """ Verify all unmatched recipients proceed in a multi-recipient session. """
        
        session_id = "sess-multi-to-002"
        token = "tok-multi-to-002"
        recipients = [
            "unknown1@example.com",
            "unknown2@example.com",
        ]
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = [
                "email_replace_filter",
                "--to", "dest1@example.com:target1@example.com",
                "dest2@example.com:target2@example.com",
            ]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        protocol_lines = _build_protocol_lines_with_multiple_rcpt_to(session_id, token, recipients)
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="\n".join(protocol_lines) + "\n", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        
        output_lines = result.stdout.strip().split("\n")
        
        filter_result_lines = [l for l in output_lines if l.startswith("filter-result|")]
        assert len(filter_result_lines) >= 2, \
            f"Expected at least 2 filter-result responses, got {len(filter_result_lines)}. Output: {output_lines}"
        
        # All results should be "proceed"
        for i, fr in enumerate(filter_result_lines[-2:]):
            assert "proceed" in fr, f"Expected proceed for recipient {i + 1}, got '{fr}'"
    
    def test_multiple_senders_one_matches_then_only_match_rewritten(self) -> None:
        """ Verify only matching senders are rewritten in a multi-sender session. """
        
        session_id = "sess-multi-from-001"
        token = "tok-multi-from-001"
        senders = [
            "sender1@example.com",  # matches
            "sender2@example.com",  # does not match
            "sender3@example.com",  # matches
        ]
        expected_sender1_replacement = "replaced1@example.com"
        expected_sender3_replacement = "replaced3@example.com"
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = [
                "email_replace_filter",
                "--from", "sender1@example.com:replaced1@example.com",
                "sender3@example.com:replaced3@example.com",
            ]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        protocol_lines = _build_protocol_lines_with_multiple_mail_from(session_id, token, senders)
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="\n".join(protocol_lines) + "\n", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        
        output_lines = result.stdout.strip().split("\n")
        
        # Should register the mail-from handler
        register_lines = [l for l in output_lines if l.startswith("register|")]
        assert any("mail-from" in l for l in register_lines), f"Expected mail-from registration. Got: {register_lines}"
        
        # Should have three filter-result responses
        filter_result_lines = [l for l in output_lines if l.startswith("filter-result|")]
        assert len(filter_result_lines) >= 3, \
            f"Expected at least 3 filter-result responses, got {len(filter_result_lines)}. Output: {output_lines}"
        
        # First sender matches -> rewrite
        first_result = filter_result_lines[-3]
        assert f"rewrite|{expected_sender1_replacement}" in first_result, \
            f"Expected sender1 rewrite, got '{first_result}'"
        
        # Second sender does not match -> proceed
        second_result = filter_result_lines[-2]
        assert "proceed" in second_result, f"Expected sender2 proceed, got '{second_result}'"
        
        # Third sender matches -> rewrite
        third_result = filter_result_lines[-1]
        assert f"rewrite|{expected_sender3_replacement}" in third_result, \
            f"Expected sender3 rewrite, got '{third_result}'"
    
    def test_multiple_senders_none_match_then_all_proceed(self) -> None:
        """ Verify all unmatched senders proceed in a multi-sender session. """
        
        session_id = "sess-multi-from-002"
        token = "tok-multi-from-002"
        senders = [
            "unknown_sender1@example.com",
            "unknown_sender2@example.com",
        ]
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = [
                "email_replace_filter",
                "--from", "sender1@example.com:replaced1@example.com",
                "sender2@example.com:replaced2@example.com",
            ]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        protocol_lines = _build_protocol_lines_with_multiple_mail_from(session_id, token, senders)
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="\n".join(protocol_lines) + "\n", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        
        output_lines = result.stdout.strip().split("\n")
        
        filter_result_lines = [l for l in output_lines if l.startswith("filter-result|")]
        assert len(filter_result_lines) >= 2, \
            f"Expected at least 2 filter-result responses, got {len(filter_result_lines)}. Output: {output_lines}"
        
        # All results should be "proceed"
        for i, fr in enumerate(filter_result_lines[-2:]):
            assert "proceed" in fr, f"Expected proceed for sender {i + 1}, got '{fr}'"
    
    def test_multiple_senders_and_recipients_mixed_matches(self) -> None:
        """ Verify matching sender and recipient addresses are rewritten independently. """
        
        session_id = "sess-multi-both-001"
        token = "tok-multi-both-001"
        sender = "sender1@example.com"  # matches
        recipients = [
            "dest1@example.com",  # matches
            "dest2@example.com",  # does not match
        ]
        expected_sender_replacement = "replaced1@example.com"
        expected_dest1_replacement = "target1@example.com"
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = [
                "email_replace_filter",
                "--from", "sender1@example.com:replaced1@example.com",
                "sender2@example.com:replaced2@example.com",
                "--to", "dest1@example.com:target1@example.com",
                "dest3@example.com:target3@example.com",
            ]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        protocol_lines = _build_protocol_lines_with_sender_and_multiple_rcpt_to(session_id, token, sender, recipients)
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="\n".join(protocol_lines) + "\n", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        
        output_lines = result.stdout.strip().split("\n")
        
        # Should register both handlers
        register_lines = [l for l in output_lines if l.startswith("register|")]
        assert any("mail-from" in l for l in register_lines), f"Expected mail-from registration. Got: {register_lines}"
        assert any("rcpt-to" in l for l in register_lines), f"Expected rcpt-to registration. Got: {register_lines}"
        
        # Should have three filter-result responses: 1 mail-from + 2 rcpt-to
        filter_result_lines = [l for l in output_lines if l.startswith("filter-result|")]
        assert len(filter_result_lines) >= 3, \
            f"Expected at least 3 filter-result responses, got {len(filter_result_lines)}. Output: {output_lines}"
        
        # First result is for mail-from (sender matches) -> rewrite
        first_result = filter_result_lines[-3]
        assert f"rewrite|{expected_sender_replacement}" in first_result, \
            f"Expected sender rewrite, got '{first_result}'"
        
        # Second result is for first rcpt-to (matches) -> rewrite
        second_result = filter_result_lines[-2]
        assert f"rewrite|{expected_dest1_replacement}" in second_result, \
            f"Expected dest1 rewrite, got '{second_result}'"
        
        # Third result is for second rcpt-to (does not match) -> proceed
        third_result = filter_result_lines[-1]
        assert "proceed" in third_result, f"Expected dest2 proceed, got '{third_result}'"
    
    def test_multiple_recipients_with_wildcard_explicit_and_fallback(self) -> None:
        """ Verify explicit recipient replacements take precedence over wildcard fallback. """
        
        session_id = "sess-wildcard-multi-to-001"
        token = "tok-wildcard-multi-to-001"
        recipients = [
            "dest1@example.com",  # explicit match
            "dest2@example.com",  # no explicit match -> wildcard
            "dest3@example.com",  # explicit match
            "dest4@example.com",  # no explicit match -> wildcard
        ]
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = [
                "email_replace_filter",
                "--to", "dest1@example.com:target1@example.com",
                "dest3@example.com:target3@example.com",
                "*:catchall@example.com",
            ]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        protocol_lines = _build_protocol_lines_with_multiple_rcpt_to(session_id, token, recipients)
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="\n".join(protocol_lines) + "\n", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        
        output_lines = result.stdout.strip().split("\n")
        
        # Should register the rcpt-to handler
        register_lines = [l for l in output_lines if l.startswith("register|")]
        assert any("rcpt-to" in l for l in register_lines), f"Expected rcpt-to registration. Got: {register_lines}"
        
        # Should have four filter-result responses
        filter_result_lines = [l for l in output_lines if l.startswith("filter-result|")]
        assert len(filter_result_lines) >= 4, \
            f"Expected at least 4 filter-result responses, got {len(filter_result_lines)}. Output: {output_lines}"
        
        # dest1 matches explicitly -> rewrite to target1
        first_result = filter_result_lines[-4]
        assert "rewrite|target1@example.com" in first_result, f"Expected dest1 explicit rewrite, got '{first_result}'"
        
        # dest2 has no explicit match -> wildcard fallback
        second_result = filter_result_lines[-3]
        assert "rewrite|catchall@example.com" in second_result, \
            f"Expected dest2 wildcard rewrite, got '{second_result}'"
        
        # dest3 matches explicitly -> rewrite to target3
        third_result = filter_result_lines[-2]
        assert "rewrite|target3@example.com" in third_result, f"Expected dest3 explicit rewrite, got '{third_result}'"
        
        # dest4 has no explicit match -> wildcard fallback
        fourth_result = filter_result_lines[-1]
        assert "rewrite|catchall@example.com" in fourth_result, \
            f"Expected dest4 wildcard rewrite, got '{fourth_result}'"
    
    def test_multiple_senders_with_wildcard_explicit_and_fallback(self) -> None:
        """ Verify explicit sender replacements take precedence over wildcard fallback. """
        
        session_id = "sess-wildcard-multi-from-001"
        token = "tok-wildcard-multi-from-001"
        senders = [
            "sender1@example.com",  # explicit match
            "sender2@example.com",  # no explicit match -> wildcard
            "sender3@example.com",  # explicit match
        ]
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = [
                "email_replace_filter",
                "--from", "sender1@example.com:replaced1@example.com",
                "sender3@example.com:replaced3@example.com",
                "*:catchall_from@example.com",
            ]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        protocol_lines = _build_protocol_lines_with_multiple_mail_from(session_id, token, senders)
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="\n".join(protocol_lines) + "\n", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        
        output_lines = result.stdout.strip().split("\n")
        
        # Should register the mail-from handler
        register_lines = [l for l in output_lines if l.startswith("register|")]
        assert any("mail-from" in l for l in register_lines), f"Expected mail-from registration. Got: {register_lines}"
        
        # Should have three filter-result responses
        filter_result_lines = [l for l in output_lines if l.startswith("filter-result|")]
        assert len(filter_result_lines) >= 3, \
            f"Expected at least 3 filter-result responses, got {len(filter_result_lines)}. Output: {output_lines}"
        
        # sender1 matches explicitly -> rewrite to replaced1
        first_result = filter_result_lines[-3]
        assert "rewrite|replaced1@example.com" in first_result, \
            f"Expected sender1 explicit rewrite, got '{first_result}'"
        
        # sender2 has no explicit match -> wildcard fallback
        second_result = filter_result_lines[-2]
        assert "rewrite|catchall_from@example.com" in second_result, \
            f"Expected sender2 wildcard rewrite, got '{second_result}'"
        
        # sender3 matches explicitly -> rewrite to replaced3
        third_result = filter_result_lines[-1]
        assert "rewrite|replaced3@example.com" in third_result, \
            f"Expected sender3 explicit rewrite, got '{third_result}'"
    
    def test_both_sender_and_recipient_with_wildcard_and_explicit_matches(self) -> None:
        """ Verify explicit and wildcard replacements work together for senders and recipients. """
        
        session_id = "sess-wildcard-both-multi-001"
        token = "tok-wildcard-both-multi-001"
        sender = "sender1@example.com"  # explicit match for --from
        recipients = [
            "dest1@example.com",  # explicit match for --to
            "dest2@example.com",  # no explicit match -> wildcard
        ]
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = [
                "email_replace_filter",
                "--from", "sender1@example.com:replaced1@example.com",
                "*:catchall_from@example.com",
                "--to", "dest1@example.com:target1@example.com",
                "*:catchall_to@example.com",
            ]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        protocol_lines = _build_protocol_lines_with_sender_and_multiple_rcpt_to(session_id, token, sender, recipients)
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="\n".join(protocol_lines) + "\n", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, f"Filter engine stderr: {result.stderr}"
        
        output_lines = result.stdout.strip().split("\n")
        
        # Should register both handlers
        register_lines = [l for l in output_lines if l.startswith("register|")]
        assert any("mail-from" in l for l in register_lines), f"Expected mail-from registration. Got: {register_lines}"
        assert any("rcpt-to" in l for l in register_lines), f"Expected rcpt-to registration. Got: {register_lines}"
        
        # Should have three filter-result responses: 1 mail-from + 2 rcpt-to
        filter_result_lines = [l for l in output_lines if l.startswith("filter-result|")]
        assert len(filter_result_lines) >= 3, \
            f"Expected at least 3 filter-result responses, got {len(filter_result_lines)}. Output: {output_lines}"
        
        # First result: mail-from, sender1 matches explicitly
        first_result = filter_result_lines[-3]
        assert "rewrite|replaced1@example.com" in first_result, \
            f"Expected sender1 explicit rewrite, got '{first_result}'"
        
        # Second result: rcpt-to, dest1 matches explicitly
        second_result = filter_result_lines[-2]
        assert "rewrite|target1@example.com" in second_result, f"Expected dest1 explicit rewrite, got '{second_result}'"
        
        # Third result: rcpt-to, dest2 has no explicit match -> wildcard
        third_result = filter_result_lines[-1]
        assert "rewrite|catchall_to@example.com" in third_result, \
            f"Expected dest2 wildcard rewrite, got '{third_result}'"
    
    def test_when_to_value_missing_colon_then_exit_error(self) -> None:
        """ Verify malformed ``--to`` replacement values produce a command-line error. """
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = ["email_replace_filter", "--to", "old@example.com"]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            EmailReplaceFilter().filter()
        ''')
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="", capture_output=True, text=True, timeout=10)
        
        assert result.returncode != 0, f"Expected non-zero exit code for invalid CLI arg, got {result.returncode}"
        assert "Invalid replacement format" in result.stderr, f"Expected error message in stderr, got: {result.stderr}"
    
    def test_when_from_value_missing_colon_then_exit_error(self) -> None:
        """ Verify malformed ``--from`` replacement values produce a command-line error. """
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = ["email_replace_filter", "--from", "old@example.com"]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            EmailReplaceFilter().filter()
        ''')
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="", capture_output=True, text=True, timeout=10)
        
        assert result.returncode != 0, f"Expected non-zero exit code for invalid CLI arg, got {result.returncode}"
        assert "Invalid replacement format" in result.stderr, f"Expected error message in stderr, got: {result.stderr}"
    
    def test_when_second_from_value_missing_colon_then_exit_error(self) -> None:
        """ Verify malformed later ``--from`` values produce a command-line error. """
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = [
                "email_replace_filter",
                "--from", "old@example.com:new@example.com", "old2@example.com",
            ]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            EmailReplaceFilter().filter()
        ''')
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="", capture_output=True, text=True, timeout=10)
        
        assert result.returncode != 0, f"Expected non-zero exit code for invalid CLI arg, got {result.returncode}"
        assert "Invalid replacement format" in result.stderr, f"Expected error message in stderr, got: {result.stderr}"
    
    def test_when_to_old_address_not_email_then_exit_error(self) -> None:
        """ Verify an invalid old address in ``--to`` is rejected. """
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = ["email_replace_filter", "--to", "notanemail:new@example.com"]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            EmailReplaceFilter().filter()
        ''')
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="", capture_output=True, text=True, timeout=10)
        
        assert result.returncode != 0, f"Expected non-zero exit code for invalid email, got {result.returncode}"
        assert "Invalid email address" in result.stderr, f"Expected error message in stderr, got: {result.stderr}"
    
    def test_when_to_new_address_not_email_then_exit_error(self) -> None:
        """ Verify an invalid replacement address in ``--to`` is rejected. """
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = ["email_replace_filter", "--to", "old@example.com:not-an-email"]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            EmailReplaceFilter().filter()
        ''')
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="", capture_output=True, text=True, timeout=10)
        
        assert result.returncode != 0, f"Expected non-zero exit code for invalid email, got {result.returncode}"
        assert "Invalid email address" in result.stderr, f"Expected error message in stderr, got: {result.stderr}"
    
    def test_when_from_old_address_not_email_then_exit_error(self) -> None:
        """ Verify an invalid old address in ``--from`` is rejected. """
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = ["email_replace_filter", "--from", "notanemail:new@example.com"]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            EmailReplaceFilter().filter()
        ''')
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="", capture_output=True, text=True, timeout=10)
        
        assert result.returncode != 0, f"Expected non-zero exit code for invalid email, got {result.returncode}"
        assert "Invalid email address" in result.stderr, f"Expected error message in stderr, got: {result.stderr}"
    
    def test_when_wildcard_as_new_address_then_exit_error(self) -> None:
        """ Verify a wildcard replacement address is rejected. """
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = ["email_replace_filter", "--to", "old@example.com:*"]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            EmailReplaceFilter().filter()
        ''')
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="", capture_output=True, text=True, timeout=10)
        
        assert result.returncode != 0, \
            f"Expected non-zero exit code for wildcard as new address, got {result.returncode}"
        assert "Invalid email address" in result.stderr, f"Expected error message in stderr, got: {result.stderr}"
    
    def test_when_localhost_email_then_success(self) -> None:
        """ Verify localhost email addresses are accepted by the command-line parser. """
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = ["email_replace_filter", "--from", "me@localhost:you@localhost"]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="", capture_output=True, text=True, timeout=10)
        
        # The filter should start successfully (exit 0 on EOF, not a parse error)
        assert result.returncode == 0, \
            f"Expected zero exit code for localhost email, got {result.returncode}. Stderr: {result.stderr}"
    
    def test_when_ip_address_domain_email_then_success(self) -> None:
        """ Verify IP-address domains are accepted by the command-line parser. """
        
        filter_script = textwrap.dedent('''\
            import sys
            sys.argv = ["email_replace_filter", "--to", "user@127.0.0.1:admin@192.168.1.1"]
            from opensmtpd_filters.email_replace import EmailReplaceFilter
            from opensmtpd_filters.filter_engine import FilterEngineException
            try:
                EmailReplaceFilter().filter()
            except FilterEngineException:
                pass
        ''')
        
        result = subprocess.run([sys.executable, "-c", filter_script],
                input="", capture_output=True, text=True, timeout=10)
        
        assert result.returncode == 0, \
            f"Expected zero exit code for IP domain email, got {result.returncode}. Stderr: {result.stderr}"
