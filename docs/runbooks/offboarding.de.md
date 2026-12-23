# Offboarding-Runbook (Austritt)

Fiktives Unternehmen: Alderfeld Maschinenbau GmbH. Alle Inhalte sind synthetisch. English version: [offboarding.en.md](offboarding.en.md).

<a id="leaver-checklist"></a>
## Offboarding-Checkliste

1. Die Führungskraft erstellt eine Austrittsanfrage in Jira mit dem Namen der Person und dem letzten Arbeitstag.
2. Die IT findet genau eine passende Person im Verzeichnis. Teilen sich zwei Personen den Namen oder passen Name und Kontoname nicht zusammen, fragt die IT bei der anfragenden Person nach. Die IT rät nie, wer gemeint ist.
3. Die IT erstellt einen Plan und stellt ihn in das Ticket. Eine freigabeberechtigte Person setzt das Ticket auf Approved (siehe [Freigaben](approvals.de.md#who-approves)).
4. Ab 18:00 Uhr Berliner Zeit am letzten Arbeitstag führt die IT die freigegebenen Schritte aus: Konto deaktivieren, Anmeldesitzungen beenden und die zulässigen Gruppenmitgliedschaften entfernen. Die Uhrzeit startet den Vorgang nicht automatisch.
5. Die IT legt eine Unteraufgabe zur [Postfachübergabe](#mailbox-handover) an. Die [Geräterückgabe](#device-return) entfällt nur, wenn für die Rolle nachweislich keine Geräte vorgesehen sind.
6. Das Ticket bleibt bis zum letzten Schritt auf Approved. Nach der [Karenzzeit](#hold-period) entfernt die IT die zulässigen Lizenzen. Gruppen und Lizenzen, die der Plan ausnimmt, prüft die IT gesondert.
7. Die IT prüft das Ergebnis und schließt das Ticket mit einem Kommentar.

Niemand verliert den Zugang vor 18:00 Uhr am letzten Arbeitstag, damit die letzte Schicht beendet werden kann. Muss jemand sofort gesperrt werden, macht das die IT von Hand in Entra. Das gehört nicht zu diesem Prozess.

Dieser Prozess deaktiviert Konten nur. Er löscht nie einen Benutzer. Eine endgültige Löschung ist eine eigene Entscheidung außerhalb dieses Prozesses.

<a id="hold-period"></a>
## Karenzzeit

Die Lizenz bleibt für die Postfachübergabe zugewiesen. Die Karenzzeit endet 30 Tage nach dem letzten Arbeitstag um 00:00 Uhr Berliner Zeit. Erst dann darf die IT die Lizenz entfernen, frühestens jedoch zum Zeitpunkt der Kontosperrung. Die Karenzzeit ist eine Unternehmenseinstellung und kann vom IT-Leiter geändert werden.

<a id="device-return"></a>
## Geräterückgabe

Die IT legt eine Unteraufgabe an, damit die Führungskraft am letzten Arbeitstag Laptop, Dockingstation, Headset, Diensthandy oder Handscanner einsammelt. Die Unteraufgabe ist erledigt, wenn die Geräte wieder im IT-Lager sind.

<a id="mailbox-handover"></a>
## Postfachübergabe

Die IT legt eine Unteraufgabe an, damit die Führungskraft entscheidet, wer den Postfachinhalt erhält oder ob eine automatische Antwort eingerichtet wird. Der Zugriff auf das Postfach einer anderen Person braucht eine eigene Anfrage und gehört nicht zum Offboarding.
