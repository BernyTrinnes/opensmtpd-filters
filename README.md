# OpenSMTPD filter collection
A collection of [OpenSMTPD](https://www.opensmtpd.org/) filters.

[OpenSMTPD filters](https://man.openbsd.org/smtpd-filters) are standalone processes that communicate with the `smtpd`
daemon via a proprietary text-based protocol to extend its functionality, as the daemon does not share memory space
with them. They operate using two streams: a **report** stream for one-way event notifications (e.g., connection,
transaction start) and a **filter** stream for two-way query/response interactions where the filter makes decisions on
SMTP phases like `connect`, `mail-from`, or `data`.

Filters can be **builtin** (e.g., checking rDNS) or **proc-exec** (external programs written in any language, such as
*Python* or *C*). They are configured in `smtpd.conf` using the `filter` directive and attached to listeners, supporting
chaining to apply multiple filters in sequence.

## Installation
The filter scripts can be installed via [pipx](https://pipx.pypa.io/stable/) (preferred) or
[pip](https://pypi.org/project/pip/).

```shell
pipx install git+https://github.com/BernyTrinnes/opensmtpd-filters
```
or
```shell
pip install git+https://github.com/BernyTrinnes/opensmtpd-filters
```

After installing, the filter must be added to `smtpd.conf`:

```text
# Define the filter
filter filter_name1 proc-exec "filter-script1-name"
filter filter_name1 proc-exec "filter-script2-name"
# Create a chain - if multiple filters are needed
filter filter_chain chain {filter_name1, filter_name2}

# Apply one filter
listen on eth0 filter filter_name2
# Apply the filter chain
listen on eth1 filter filter_chain
```

## Filter
The currently available filters:
- [filter-report-events](#filter-report-events).
- [filter-email-replace](#filter-email-replace).

### filter-report-events
This filter logs all supported report events and filter requests. By default, events are written to `stderr`.

This filter accepts one optional argument to configure the output.
- **--output** FILE - write events to FILE instead of `stderr`. If FILE already exists, new events are appended.

Example configuration for `smtpd.conf`:
```text
filter "report_events" proc-exec "filter-report-events --output /var/log/smtpd-events.log"
listen on eth0 filter report_events
```

### filter-email-replace
This filter will replace the email address of the sender and/or recipient to the given value.

This filter accepts two optional arguments to configure the replacements.
- **--from** OLD:NEW - replace sender address **OLD** with **NEW**. Multiple replacements must be separated by '` `'
(space). Use **\*:NEW** to replace all senders with **NEW**.
- **--to** OLD:NEW - replace recipient address **OLD** with **NEW**. Multiple replacements must be separated by '` `'
(space). Use **\*:NEW** to replace all recipients with **NEW**.

Example configuration for `smtpd.conf`:
```text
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

# Apply the filter
listen on eth0 filter email_replace
```
