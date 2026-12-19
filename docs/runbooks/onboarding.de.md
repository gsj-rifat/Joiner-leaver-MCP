# Onboarding-Runbook (Eintritt)

Fiktives Unternehmen: Alderfeld Maschinenbau GmbH. Alle Inhalte sind synthetisch. English version: [onboarding.en.md](onboarding.en.md).

<a id="checklist"></a>
## Onboarding-Checkliste

1. Die Führungskraft erstellt mindestens 5 Arbeitstage vor dem Eintritt eine Eintrittsanfrage in Jira. Sie nennt die Person (Vor- und Nachname), die Rolle oder Abteilung, das Eintrittsdatum und die Führungskraft.
2. Die IT prüft die Anfrage, erstellt einen Plan und stellt ihn in das Ticket.
3. Eine freigabeberechtigte Person setzt das Ticket auf Approved (siehe [Freigaben](approvals.de.md#who-approves)). Die anfragende Person darf nie selbst freigeben.
4. Die IT legt das Konto an (bis zum Eintrittsdatum deaktiviert), setzt den Nutzungsstandort DE, fügt die Gruppen der Rolle hinzu, weist die Lizenz zu und legt eine Unteraufgabe für das Hardware-Paket an.
5. Die IT prüft das Ergebnis und schließt das Ticket mit einem Kommentar.

Der Kontoname lautet `vorname.nachname@test.example.com` in Kleinbuchstaben. Umlaute werden als ae, oe, ue geschrieben, ß als ss. Doppelnamen behalten den Bindestrich.

<a id="start-date"></a>
## Eintrittsdatum und fehlende Angaben

Das Konto bleibt bis zum Morgen des Eintrittstags deaktiviert. Fehlt der Nachname, die Rolle oder das Eintrittsdatum, fragt die IT vor der Planung bei der anfragenden Person nach. Die IT rät nie einen Nachnamen und kopiert nie die Zugriffe einer anderen Person.

An diesem Morgen aktiviert die IT das Konto, setzt im Entra Admin Center ein vorläufiges Passwort und übergibt es persönlich. Die neue Person wählt bei der ersten Anmeldung ein eigenes. Ein Passwort wird nie per E-Mail oder Chat verschickt und nie in ein Ticket geschrieben.

<a id="role-accounting"></a>
## Rolle: Buchhaltung

- Gruppen: `GRP-All-Staff`, `GRP-Finance`, `GRP-ERP-Finance`
- Lizenz: `M365_BUSINESS_STANDARD`
- Hardware-Paket: Laptop, Dockingstation, Headset
- Auch genannt: Rechnungswesen, Finanzbuchhaltung, Lohnbuchhaltung, Controlling

<a id="role-sales"></a>
## Rolle: Vertrieb

- Gruppen: `GRP-All-Staff`, `GRP-Sales`, `GRP-CRM-Users`
- Lizenz: `M365_BUSINESS_STANDARD`
- Hardware-Paket: Laptop, Dockingstation, Diensthandy
- Auch genannt: Außendienst, Innendienst, Verkauf

<a id="role-it-support"></a>
## Rolle: IT-Support

- Gruppen: `GRP-All-Staff`, `GRP-IT`, `GRP-Helpdesk`
- Lizenz: `M365_BUSINESS_PREMIUM`
- Hardware-Paket: Laptop, Dockingstation, Headset
- Der IT-Support erhält durch das Onboarding keine Administratorrechte. Adminrechte sind eine eigene Änderung, die der IT-Leiter freigibt.

<a id="role-warehouse"></a>
## Rolle: Lager

- Gruppen: `GRP-All-Staff`, `GRP-Warehouse`, `GRP-Scanner-Users`
- Lizenz: `M365_BUSINESS_BASIC`
- Hardware-Paket: Handscanner (kein Laptop, das Lager nutzt gemeinsame Arbeitsplätze)
- Auch genannt: Logistik, Kommissionierung, Versand, Wareneingang

<a id="role-management"></a>
## Rolle: Geschäftsleitung

- Gruppen: `GRP-All-Staff`, `GRP-Management`, `GRP-Board-Reports`
- Lizenz: `M365_BUSINESS_PREMIUM`
- Hardware-Paket: Laptop, Dockingstation, Diensthandy
- Auch genannt: Geschäftsführung, Prokura
