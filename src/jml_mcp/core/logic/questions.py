# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from jml_mcp.core.entities.subject import Question, QuestionCode

_Q = QuestionCode
# Everyone who sees the ticket reads these, so they name no account and repeat no field value.
_TEXTS = {
    _Q.REQUEST_TYPE: "Is this request for a joiner or a leaver? Please set the request type.",
    _Q.NAME_MISSING: "Who is this request for? Please fill in the first and last name.",
    _Q.NAME_UNUSABLE: "Please check the name. It needs a first and a last name, without titles or "
    "other additions. If it is correct, IT has to choose the account name by hand.",
    _Q.ROLE_MISSING: "Which role will this person have? Please fill in the role.",
    _Q.ROLE_UNKNOWN: "This role is not in the role matrix. Which existing role fits best?",
    _Q.START_DATE_MISSING: "What is the first working day? Please fill in the start date.",
    _Q.END_DATE_MISSING: "What is the last day? Please fill in the end date.",
    _Q.DATES_REVERSED: "The end date is before the start date. Please correct the dates.",
    _Q.ACCOUNT_EXISTS: "An account with the name this person would get already exists. Is this "
    "someone who already works here, or a new person with the same name?",
    _Q.PERSON_NOT_FOUND: "Nobody with exactly this name is in the directory. Please check the "
    "spelling.",
    _Q.PERSON_AMBIGUOUS: "More than one person has this name. Please fill in the account name "
    "(UPN) of the person who is leaving.",
    _Q.UPN_MISMATCH: "The account name (UPN) and the person's name do not belong together. Which "
    "one is right?",
    _Q.ROLE_MISMATCH: "The person with this name does not have the role in the request. Is this "
    "the right person?",
}


def ask(code: QuestionCode) -> Question:
    return Question(code=code, text=_TEXTS[code])
