# Proxy HSTS (not applied)

This note describes a response header for the reverse proxy in front of this page. The image does not send it, and nothing here turns it on.

Apply it only at deploy time, after owner approval, and only on the one host that is chosen. That host is still undecided. The recommended name is `backtest.signatureconnects.com`. The alternative is a path under `sandbox.signatureconnects.com`.

Header, for the chosen host only:

    Strict-Transport-Security: max-age=86400

Do not add `includeSubDomains`. Do not add `preload`.
