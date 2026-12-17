# Matching recipients to a campaign's fields

A recipient is one object whose keys are the campaign's field keys. Which fields a campaign has,
and which of them it needs, differs per campaign: always read them from
`python3 scripts/campaign.py campaign CAMPAIGN_ID` and never from memory or from another campaign.

```json
{ "key": "triggering_event", "label": "Triggering Event", "group": "Personalization",
  "description": "One recent fact about the recipient or their company that makes this video timely. The opening is written around it and states it as true.",
  "requirement": "expected", "usedIn": ["opening"] }
```

## What `requirement` means

| Value | Meaning | When it is empty |
|---|---|---|
| `required` | The campaign cannot produce the recipient without it | The script refuses the file |
| `expected` | The campaign is set up to use it | The video is still made, and that part is left out for this recipient. Tell the person which recipients this touches |
| `optional` | The campaign does not use it | Nothing |

**Send what the campaign uses, and nothing else.** A value for an `optional` field does nothing
in the video or on the page, and a recipient cannot be changed afterwards, so leave it out:
priorities on a campaign without a company scene, a clothing colour, a language. Tell the person
which of their columns you left out and why, in the words of the field's `description`. The one
exception is plain facts about the recipient that are kept with them: their e-mail address, role,
industry, country and website. `add-recipients` without `--send` names every such value under
`notUsed`; take them out of the file before you send it.

Send only keys the campaign has. Leave out a key that has no value, do not send an empty string
or a placeholder such as "n/a": the campaign would speak it.

## What `usedIn` means

`usedIn` says where the campaign **speaks** the value, in the presenter's voice.

| Value | Meaning |
|---|---|
| `opening` | In the story's first scene, rewritten for this recipient |
| `closing` | In the story's last scene, rewritten for this recipient |
| `context` | In the scene the campaign adds about the recipient's company |
| empty | Not spoken. It can still be shown (the viewing page's welcome line and button), used for a picture, or needed to produce (the presenter's e-mail); `requirement` tells |

Read it from the campaign, never from a field's `label` or `group`: those are headings of the
sheet and can say "Scenes 1 & 3" on a campaign that only rewrites the opening.

## Make every spoken value fit the story

Run `python3 scripts/campaign.py story CAMPAIGN_ID` and read the whole story first. The scene
marked `opening` is rewritten around the values with `usedIn: ["opening"]`, and the scenes
without a mark follow it unchanged for everyone. So a value is right when:

1. **It is a fact about this recipient**, in the person's data. The video states it as true.
2. **It leads into the next scene.** If the story goes on about securing AI, a triggering event
   about a new warehouse gives an opening the rest of the video does not pick up. Say so and let
   the person choose another fact; do not bend the fact to fit.
3. **It reads as it is spoken.** One sentence or less, no list, no link, no abbreviation the
   presenter would stumble on, no line break.
4. **It does not repeat what the story already says** in an unchanged scene.
5. **It does not say what the closing asks.** When the last scene carries the call to action,
   the opening does not make the same request.

When a value fails one of these, show it to the person with the scene it clashes with and your
proposal. `add-recipients` without `--send` adds its own `warnings` for the mechanical cases: a
placeholder such as "n/a", a line break, a long text, a spoken name that looks like a full name,
a spoken company with its legal form.

## What each field is for

Every field of a campaign's standard sheet comes with a `description`: what belongs in it and how
the campaign uses the value. **Read it from the campaign, for every field you fill.** It is the
platform's own statement, so it wins over this file, over the field's label and over what a
similar field meant on another campaign. A field whose description says the campaign does not use
the value today changes nothing in the video: leave it out, and say so when the person gave it.

Should a field come without a `description`, do not guess from its label: ask the person what it
is for before you fill it.

What the descriptions do not say, and you add:

| Field | Watch for |
|---|---|
| `recipientId` | Use the person's CRM id when they have one. Never reuse an id for a second video to the same person: make a new one and say so |
| the spoken name, the spoken company | When the file has no such column, propose them from the full name and the company, and show them |
| `triggering_event`, `relationship_context` | One fact each, in a sentence. The relationship is said by the presenter about themselves: with more than one presenter, check it is true for the presenter of that recipient |
| `welcome_message`, `cta_message` | Short. They are shown on the viewing page, not spoken. The button and its label are the campaign's; `cta_message` is a line next to it |
| the image fields | The value is the name of an image in the campaign's library, not a file or a link. Only send a name the person gave you |
| `repEmail`, `repFirstName`, `repLastName` | The presenter must have given consent before a batch starts. `add-recipients` says, before and after adding, who cannot present yet; `invite` asks them (SKILL.md, step 5) |
| `email` | LatentCast sends nothing to it. It is stored with the recipient |

## How to match

1. **Match by meaning, not by spelling.** "What happened", "Trigger", "News" all mean the
   triggering event. A column you cannot place stays out: say which.
2. **Do not write the content yourself.** The person's facts go in as they are. You may shorten a
   paragraph to its one fact, and you may derive the spoken name from the full name. Anything
   else you add is something the video will say in the presenter's voice about a real person.
3. **One fact per field.** A cell with three facts makes the narrative pick one, and it picks
   without knowing which matters.
4. **Keep the person's language.** The story's language is the campaign's; the facts are spoken
   as given.
5. **Show the result before it is sent**: the matching as a small table, one recipient in full,
   and the empty `expected` fields per recipient.

## More than one presenter

When the recipients name different presenters, make one batch per presenter. A batch starts as
one unit, so a presenter who cannot produce yet would hold back the recipients of the others.

## From a Personalization Canvas workbook

The sheet has its field labels in row 2, a switch per column in row 3 and one recipient per row
from row 4. The labels are the campaign's field labels, so match column label to field `label`
and use the field's `key`. Columns switched off in row 3 are usually `optional` on the campaign:
leave them out.
