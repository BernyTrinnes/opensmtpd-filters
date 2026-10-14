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
