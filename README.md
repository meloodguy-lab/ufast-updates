# ufast-updates

سيرفر تحديثات نظام **ufast** للكمبيوتر.

- `latest.json` — يصف آخر إصدار متوفّر (version / file / sha256 / notes).
- `updates/` — ملفات التحديث الصغيرة (`ufast-upd-*.squashfs`).

نظام ufast يقرأ `latest.json`، وإذا كان فيه إصدار أحدث ينزّل الملف من `updates/`، يتأكد من بصمته (SHA-256)، ويثبّته.

This repository hosts over-the-air update layers for the ufast PC system. Files are served over HTTPS via raw.githubusercontent.com and verified by SHA-256 before install.
