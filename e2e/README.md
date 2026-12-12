# End-to-End-Tests

`uebernahme/` enthält den Probelauf für Übernahme, Sicherung und Wiederherstellung
(`probelauf.sh`, CI-Job `probelauf`, HL-307 und HL-507): Eine Quelle mit Demodaten wird ausgeführt,
im Ziel eingespielt und über die API geprüft; danach folgen Sicherung, Neuinstallation und
Wiederherstellung. Nur synthetische Daten.

Die Browser-Tests mit Playwright und die Barrierefreiheitsprüfung mit axe kommen mit
Version 0.4.0 (HL-601–603, siehe `docs/ANFORDERUNG_HERAUSLOESUNG.md`, Abschnitt 7).

Bis dahin prüft die CI den laufenden Stapel im Job `compose` (`compose.yaml` mit
`compose.test.yaml`): Healthcheck, Herkunftsprüfung, Sicherheits-Header, ein einziger Port.
