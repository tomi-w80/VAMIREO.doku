# End-to-End-Tests

Noch leer. Die Browser-Tests mit Playwright und die Barrierefreiheitsprüfung mit axe kommen mit
Version 0.4.0 (HL-601–603, siehe `docs/ANFORDERUNG_HERAUSLOESUNG.md`, Abschnitt 7).

Bis dahin prüft die CI den laufenden Stapel im Job `compose` (`compose.yaml` mit
`compose.test.yaml`): Healthcheck, Herkunftsprüfung, Sicherheits-Header, ein einziger Port.
