# Onboarding runbook (joiner)

Fictional company: Alderfeld Maschinenbau GmbH. All content is synthetic. German version: [onboarding.de.md](onboarding.de.md).

<a id="checklist"></a>
## Onboarding checklist

1. The manager opens a joiner request in Jira, at least 5 working days before the start date. It names the person (first and last name), the role or department, the start date and the manager.
2. IT checks the request, builds a plan and posts it on the ticket.
3. An approver moves the ticket to Approved (see [approvals](approvals.en.md#who-approves)). The requester can never approve.
4. IT creates the account (disabled until the start date), sets the usage location to DE, adds the groups of the role, assigns the licence and opens a sub-task for the hardware kit.
5. IT verifies the result and closes the ticket with a comment.

The account name is `first.last@test.example.com`, in lower case. Umlauts are written ae, oe, ue and ß is written ss. A double surname keeps its hyphen.

<a id="start-date"></a>
## Start date and missing information

The account stays disabled until the morning of the start date. If the surname, the role or the start date is missing, IT asks the requester before planning. IT never guesses a surname or copies the access of another person.

On that morning IT enables the account, sets a temporary password in the Entra admin center and hands it over in person. The employee chooses their own at the first sign-in. A password is never sent by email or chat and never written in a ticket.

<a id="role-accounting"></a>
## Role: Accounting

- Groups: `GRP-All-Staff`, `GRP-Finance`, `GRP-ERP-Finance`
- Licence: `M365_BUSINESS_STANDARD`
- Hardware kit: laptop, docking station, headset
- Also called: bookkeeping, payroll accounting, controlling, finance team

<a id="role-sales"></a>
## Role: Sales

- Groups: `GRP-All-Staff`, `GRP-Sales`, `GRP-CRM-Users`
- Licence: `M365_BUSINESS_STANDARD`
- Hardware kit: laptop, docking station, mobile phone
- Also called: field sales, inside sales, account manager

<a id="role-it-support"></a>
## Role: IT support

- Groups: `GRP-All-Staff`, `GRP-IT`, `GRP-Helpdesk`
- Licence: `M365_BUSINESS_PREMIUM`
- Hardware kit: laptop, docking station, headset
- IT support does not receive administrator rights through onboarding. Admin rights are a separate change, approved by the IT lead.

<a id="role-warehouse"></a>
## Role: Warehouse

- Groups: `GRP-All-Staff`, `GRP-Warehouse`, `GRP-Scanner-Users`
- Licence: `M365_BUSINESS_BASIC`
- Hardware kit: handheld scanner (no laptop, warehouse staff use shared workstations)
- Also called: logistics, picking, shipping, goods receipt

<a id="role-management"></a>
## Role: Management

- Groups: `GRP-All-Staff`, `GRP-Management`, `GRP-Board-Reports`
- Licence: `M365_BUSINESS_PREMIUM`
- Hardware kit: laptop, docking station, mobile phone
- Also called: executive management, procuration
