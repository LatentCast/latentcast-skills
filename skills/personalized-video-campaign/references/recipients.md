# Matching recipients to a campaign's fields

A recipient is one object whose keys are the campaign's field keys. Which fields a campaign has,
and which of them it needs, differs per campaign: always read them from
`python3 scripts/campaign.py campaign CAMPAIGN_ID` and never from memory or from another campaign.

```json
{ "key": "triggering_event", "label": "Triggering Event", "group": "Personalization",
  "requirement": "expected", "usedIn": ["opening"] }
```

## What `requirement` means

| Value | Meaning | When it is empty |
|---|---|---|
| `required` | The campaign cannot produce the recipient without it | The script refuses the file |
| `expected` | The campaign is set up to use it | The video is still made, and that part is left out for this recipient. Tell the person which recipients this touches |
| `optional` | The campaign does not use it | Nothing. Leave it out |

Send every column the person gave that the campaign has a field for, the `optional` ones too: an
e-mail address or a role costs nothing and stays with the recipient. Send only keys the campaign
has. Leave out a key that has no value, do not send an empty string or
a placeholder such as "n/a": the campaign would speak it.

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

## The fields you will usually meet

Keys can differ per campaign; these are the common ones.

| Key | What it is | Watch for |
|---|---|---|
| `recipientId` | The person's own id for this recipient, unique on the campaign. It comes back on every result | Use their CRM id when they have one. Never reuse an id for a second video to the same person: make a new one and say so |
| `fullName`, `company` | Written name and company: on the viewing page and in the message texts | |
| the spoken name, the spoken company | How the presenter says them aloud. The labels name the scenes they are spoken in | First name only, as one would say it; the company without its legal form ("Norvik", not "Norvik Logistics B.V."). When the file has no such column, propose them and show them |
| `triggering_event` | What happened that makes this video timely | One fact, in a sentence. The narrative is written from it |
| `relationship_context` | How the presenter and the recipient know each other | One fact |
| `strategic_priorities`, `relevance_signals` | What the recipient works towards, and why it matters now | Used by campaigns that personalize the middle of the story |
| `welcome_message`, `cta_message` | The line above the video on the viewing page, and the text of its button | Short. They are shown, not spoken |
| `repEmail`, `repFirstName`, `repLastName` | The presenter: who speaks in this recipient's video | The presenter must have given consent before a batch starts. `add-recipients` says, before and after adding, who cannot present yet; `invite` asks them (SKILL.md, step 5). The first name is spoken when `usedIn` says so |
| `email` | The recipient's address | LatentCast sends nothing to it. It is stored with the recipient |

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
