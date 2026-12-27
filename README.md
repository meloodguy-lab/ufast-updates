# ufast-updates

Updates for ufast, an Arabic Islamic system for phones and computers.

- `s/` holds the signed lists that ufast reads. Each is `{"d": the list as text, "s": the maker's signature}`.
- `updates/` holds the updates themselves. Each carries the maker's signature at its end, over its name and its contents. ufast refuses anything else.
- `latest.json` is kept for versions before 10.
- Voices, engines and graphics drivers come with their own licences.
