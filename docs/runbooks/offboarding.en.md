# Offboarding runbook (leaver)

Fictional company: Alderfeld Maschinenbau GmbH. All content is synthetic. German version: [offboarding.de.md](offboarding.de.md).

<a id="leaver-checklist"></a>
## Offboarding checklist

1. The manager opens a leaver request in Jira with the person's name and the last working day.
2. IT finds exactly one matching person in the directory. If two people share the name, or the name and the account name do not match, IT asks the requester. IT never guesses who is meant.
3. IT builds a plan and posts it on the ticket. An approver moves the ticket to Approved (see [approvals](approvals.en.md#who-approves)).
4. On the last working day, from 18:00, IT disables the account, revokes all sign-in sessions and removes all group memberships.
5. IT opens two sub-tasks: [device return](#device-return) and [mailbox handover](#mailbox-handover).
6. After the [hold period](#hold-period) IT removes the licence.
7. IT verifies the result and closes the ticket with a comment.

Nobody loses access before 18:00 on the last working day, so the last shift can be finished. If someone has to be locked out at once, IT does it by hand in Entra. That is not part of this process.

This process only disables accounts. It never deletes a user. Permanent deletion is a separate decision outside this process.

<a id="hold-period"></a>
## Hold period

The licence stays assigned for 30 days after the last working day. This keeps the mailbox available for the handover. When the 30 days have passed, IT removes the licence. The hold period is a company setting and can be changed by the IT lead.

<a id="device-return"></a>
## Device return

IT opens a sub-task so that the manager collects the laptop, docking station, headset, mobile phone or handheld scanner on the last working day. The sub-task is closed when the items are back in the IT store.

<a id="mailbox-handover"></a>
## Mailbox handover

IT opens a sub-task so that the manager decides who receives the mailbox content or an automatic reply. Access to another person's mailbox needs its own request and is not part of offboarding.
