# Offboarding-Runbook (Austritt)

Fiktives Unternehmen: Alderfeld Maschinenbau GmbH. Alle Inhalte sind synthetisch. English version: [offboarding.en.md](offboarding.en.md).

<a id="leaver-checklist"></a>
## Offboarding-Checkliste

1. Die Führungskraft erstellt eine Austrittsanfrage in Jira mit dem Namen der Person und dem letzten Arbeitstag.
2. Die IT findet genau eine passende Person im Verzeichnis. Teilen sich zwei Personen den Namen oder passen Name und Kontoname nicht zusammen, fragt die IT bei der anfragenden Person nach. Die IT rät nie, wer gemeint ist.
3. Die IT erstellt einen Plan und stellt ihn in das Ticket. Eine freigabeberechtigte Person setzt das Ticket auf Approved (siehe [Freigaben](approvals.de.md#who-approves)).
4. Am letzten Arbeitstag ab 18:00 Uhr deaktiviert die IT das Konto, beendet alle Anmeldesitzungen und entfernt alle Gruppenmitgliedschaften.
5. Die IT legt zwei Unteraufgaben an: [Geräterückgabe](#device-return) und [Postfachübergabe](#mailbox-handover).
6. Nach der [Karenzzeit](#hold-period) entfernt die IT die Lizenz.
7. Die IT prüft das Ergebnis und schließt das Ticket mit einem Kommentar.

Niemand verliert den Zugang vor 18:00 Uhr am letzten Arbeitstag, damit die letzte Schicht beendet werden kann. Muss jemand sofort gesperrt werden, macht das die IT von Hand in Entra. Das gehört nicht zu diesem Prozess.

Dieser Prozess deaktiviert Konten nur. Er löscht nie einen Benutzer. Eine endgültige Löschung ist eine eigene Entscheidung außerhalb dieses Prozesses.

<a id="hold-period"></a>
## Karenzzeit

Die Lizenz bleibt 30 Tage nach dem letzten Arbeitstag zugewiesen. So bleibt das Postfach für die Übergabe verfügbar. Nach Ablauf der 30 Tage entfernt die IT die Lizenz. Die Karenzzeit ist eine Unternehmenseinstellung und kann vom IT-Leiter geändert werden.

<a id="device-return"></a>
## Geräterückgabe

Die IT legt eine Unteraufgabe an, damit die Führungskraft am letzten Arbeitstag Laptop, Dockingstation, Headset, Diensthandy oder Handscanner einsammelt. Die Unteraufgabe ist erledigt, wenn die Geräte wieder im IT-Lager sind.

<a id="mailbox-handover"></a>
## Postfachübergabe

Die IT legt eine Unteraufgabe an, damit die Führungskraft entscheidet, wer den Postfachinhalt erhält oder ob eine automatische Antwort eingerichtet wird. Der Zugriff auf das Postfach einer anderen Person braucht eine eigene Anfrage und gehört nicht zum Offboarding.
