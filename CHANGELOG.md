# Changelog

## 1.1.0

- Add a `duplicates` command that lists contacts sharing the same phone digits.
- Print how many contacts a `search` matched, matching the totals that `list` and `count` already report.
- Collapse repeated whitespace in search queries so they match stored names the same way `add` and `update` normalize them.
- Reject email addresses whose local part starts or ends with a dot or contains two dots in a row.
- Reject phone numbers with a plus sign anywhere other than the first character.
- Reject storage files that contain duplicate contact ids instead of loading ambiguous data.
- Expand the test suite for storage save and reload, path selection, and CLI import and export error paths.

## 1.0.0

- Initial release: add, list, count, search, show, update, and delete commands with JSON file storage, plus CSV export and import.
