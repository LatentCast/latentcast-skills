---
name: personalized-video-campaign
description: >-
  Send personalized videos to a list of people with LatentCast, through its API: add the
  recipients to a campaign, put them in a batch, start it, review the narratives when the campaign
  asks for it, and report each person's viewing page, preview images and message texts. Checks the
  API key, the campaign, the recipients and the presenter before anything is produced, and asks
  before every step that uses credits. Use when someone wants to send personalized videos,
  personalized video outreach or follow-up videos to a list, run or check a LatentCast campaign or
  batch, approve narratives, or collect the viewing page links of a batch.
---

# Run a personalized video campaign

Someone gives you a list of people and the name of a campaign. You get each of them a personal
video on its own viewing page, and you report what was made. The campaign itself, its story,
presenter and settings, was set up in the LatentCast app by them or a colleague; this skill runs
it, it does not build it.

**You are spending someone's credits and speaking in their name.** A started batch produces a
video for every recipient in it, and a recipient that was added cannot be changed or removed
through the API. So the two rules that matter most: show before you add, and ask before you start.

## What you need

- **A LatentCast API key** in the environment variable `LATENTCAST_API_KEY`, with **Read and
  write** access. It is made in the app under Manage org → Developers (organization admins).
- **A campaign that takes batches**, set up and active in the app.
- **The recipients**, in any form: a file, a table, a paste.
- **Python 3.10 or later** and a shell that can reach the internet. No package to install.

**Never ask for the key in the conversation, and never print it.** If it is not set, say how to
set it (`export LATENTCAST_API_KEY=...` in the shell the assistant runs in) and stop. A key that
was pasted into a conversation should be replaced in the app.

**No shell, or no network?** Then you cannot make the calls. Read
[`references/guide-mode.md`](references/guide-mode.md): you still prepare the recipients and tell
the person exactly what to run and what to look for.

## The script

Every step is one command of [`scripts/campaign.py`](scripts/campaign.py). Use it for every call;
do not write your own requests. The path is relative to this skill's own folder: run it from
there, or with the folder's full path in front. It reads the key from the environment, answers in JSON, and
refuses to do the four things that cannot be taken back unless you pass the switch for it:

| Command | Without the switch | With it |
|---|---|---|
| `add-recipients … --send` | Checks the rows, sends nothing | Adds the recipients |
| `invite … --send` | Says who would be asked, asks nobody | Asks presenters for consent |
| `start … --yes` | Runs the start check, says what would start | Starts production |
| `approve … --yes` | Says what would be released | Releases production |

**The switch is the person's yes, not yours.** Run the command without it, tell the person what
it answered, **end your reply with the question, and stop.** The switch goes on in a later turn,
after the person answered. Never run a command with its switch in the same turn in which you first
showed what it would do.

**The request itself is not the yes.** "Send videos to the people in this file" tells you what
they want. It was said before they saw how their columns were matched, what is left out, whether
the batch can start and what it will use. Each of the four needs its own yes, given after you put
its facts in front of them.

## The steps

### 1. Check the key

```bash
python3 scripts/campaign.py check-key
```

Say which organization the key belongs to: the person should know where their recipients go. When
`canWrite` is false, stop here and ask for a Read and write key. Do not try a write with a read
key, and note that planning a batch counts as a write.

### 2. Find the campaign

```bash
python3 scripts/campaign.py campaigns --name "part of the name"
python3 scripts/campaign.py campaign CAMPAIGN_ID
```

Several campaigns match: list them and ask. None matches: list what there is. Then read the
campaign and tell the person three things before you go on:

- **`status`.** Only an `active` campaign starts batches. A draft is finished in the app.
- **`reviewGate`.** On: the narratives are written first and wait for approval, and no video is
  made before that. Off: videos are produced straight after the start.
- **`producesUntil`.** `viewing_pages` means every recipient ends with a live viewing page. With
  `personalized_stories` or `proxy_videos` the batch stops earlier and a colleague finishes it in
  the app: say so now, not at the end.

### 3. Read the story, then match the recipients to the campaign's fields

```bash
python3 scripts/campaign.py story CAMPAIGN_ID
```

**Read the story before you write a single value.** It is what every video says, scene by scene.
A scene marked `opening` or `closing` is rewritten for each recipient from their values; a scene
without a mark is spoken as shown, to everyone; `addsContextScene` means the campaign adds one
scene about the recipient's company. `fieldsSpokenIn` lists, per part, the fields that are spoken
there. A value is spoken as a fact, in the presenter's voice, inside this story: it has to fit
what the scenes around it say.

The campaign's `fields` say what a recipient can carry: each has a `key`, a `label`, a
`description` of what belongs in it, a `requirement` and `usedIn`. Match the person's columns to them and write the recipients to a JSON
file, one object per recipient with the field keys. How to match, how to read `requirement` and
`usedIn`, and what makes a value fit the story is in
[`references/recipients.md`](references/recipients.md).

```bash
python3 scripts/campaign.py add-recipients CAMPAIGN_ID recipients.json
```

Without `--send` this checks and sends nothing. Then **show the person, before anything is
added:**

- which of their columns went to which field, and any column you left out;
- every `required` field that is empty: that recipient would not be produced;
- every `expected` field that is empty: that part of the video is left out for that recipient;
- every line of `warnings`: a value that would sound wrong when spoken, with your proposal;
- every line of `notUsed`: a value the campaign does nothing with. Take it out of the file and
  say which column you dropped and why;
- any value that does not fit the story you read, and why;
- `presenters`: who presents these recipients, and who of them cannot present yet (step 5);
- how many recipients, and one of them in full so they can see what the campaign receives.

Ask whether to add them. **A recipient cannot be changed or removed through the API afterwards,**
only in the app, so a wrong name spoken in a video is fixed now or not at all.

### 4. Add them and make the batch

```bash
python3 scripts/campaign.py add-recipients CAMPAIGN_ID recipients.json --send
python3 scripts/campaign.py create-batch CAMPAIGN_ID --rows ROW_ID,ROW_ID --name "Follow-ups, week 51"
```

Pass `create-batch` exactly the `rowIds` that `add-recipients` answered. A campaign often has
other recipients waiting in no batch, added earlier by someone else; `create-batch` leaves those
where they are and answers how many as `leftWaiting`. Mention them, do not batch them.

The batch is a draft now. Nothing is produced yet.

`RECIPIENT_EXISTS` means these ids are on the canvas already, usually from an earlier try. Do not
invent new ids to get past it: `python3 scripts/campaign.py waiting CAMPAIGN_ID` shows the rows
that wait for a batch, and the person decides whether those are theirs.

### 5. Presenters who cannot present yet

The presenter is the person who speaks in a recipient's video, and nobody's face and voice are
used without their own consent. `add-recipients --send` answers `presentersNotReady`: the
presenters of these recipients who cannot present now, each with a `reason` and an `inviteState`.
When it is empty, go on to step 6.

```bash
python3 scripts/campaign.py presenters CAMPAIGN_ID
python3 scripts/campaign.py invite CAMPAIGN_ID presenter@their-company.example
```

Tell the person who cannot present and why. A presenter whose `inviteState` is `not_invited` and
whose reason is `consent_missing` was never asked: `invite` asks them. Without `--send` it says
who would be asked and asks nobody. **Ask the person first, by name of the presenter:** the invite
opens a consent request in that presenter's LatentCast account, and someone who has no account
gets one and an invitation by e-mail, in the organization's name. An organization's keys can ask
at most 20 new presenters a day.

```bash
python3 scripts/campaign.py invite CAMPAIGN_ID presenter@their-company.example --send
```

Report the `outcome` per address in the API's words (they are explained in
[`references/when-it-stops.md`](references/when-it-stops.md)). Then **stop and say what happens
next: consent is the presenter's own act and comes when they get to it: a minute for someone who
has an avatar and a voice, longer for someone new.** Do not wait in a loop. When the
person comes back, `presenters` shows whether `canPresent` is true; only then start the batch.
You can make the batch in the meantime, it stays a draft.

Every other reason (no finished avatar or voice, a voice that lacks the language, a rejection in
review) is put right in the app by the presenter or a colleague; the invite does not help there.

### 6. Ask, then start

```bash
python3 scripts/campaign.py start BATCH_ID
```

Without `--yes` this runs the start check and starts nothing. When it answers `canStart: false`,
go to [`references/when-it-stops.md`](references/when-it-stops.md), explain each blocker and what
the person can do, and stop. A blocked batch stays a draft and uses nothing.

When it can start, **ask the person, with these facts in the question:**

- how many recipients, on which campaign;
- that starting uses their organization's credits;
- whether the narratives will wait for their approval first or videos are made straight away;
- how far it produces (`producesUntil`).

Only after their yes:

```bash
python3 scripts/campaign.py start BATCH_ID --yes
```

### 7. Wait

```bash
python3 scripts/campaign.py wait BATCH_ID
```

It reads the batch every 15 seconds and prints a line when something changes. A video takes
minutes, not seconds: two recipients are typically done in about ten minutes. Tell the person it
is running and what you are waiting for. The command ends when the batch rests:

| It ends with | Meaning | You |
|---|---|---|
| `awaiting_review` | The narratives are written and wait for approval | Step 8 |
| `completed` | Every recipient is done | Step 9 |
| `completed_with_failures` | Done, some recipients failed | Step 9, failures first |
| `holdingForCredits` | The credits do not cover the next step | Say so; it goes on when credits are added in the app |
| `paused`, `stopped`, `blocked` | A person did this in the app | Say so; it is theirs to undo |
| exit code 3 | Still running after the time given | Run `wait` again |

### 8. Review the narratives, when the campaign asks

```bash
python3 scripts/campaign.py narratives BATCH_ID
```

Each recipient's narrative has up to three pieces: `opening`, `context` and `closing`. **Quote
every piece in full, in the conversation,** per recipient, and mark a piece whose `personalized`
is false: it is the same for everyone. Do not summarize: the person approves the words the video
will speak.

Then check each narrative against what the person gave you for that recipient. **You are looking
for what is wrong, not for what is missing.** Name:

- anything stated that is not in their data;
- a fact that shifted in the writing (a test that became a pilot, a place that became an event);
- a personal piece that no longer fits the scenes after it (you read them in step 3);
- a name or company that reads wrong, and anything odd in spelling or spacing.

**A value that was not spoken is not a finding.** The narrative is written to a length: the
writer chooses among the recipient's values and leaves some out, or uses part of one, and a
recipient with many values never hears them all. That is how it is meant to work. Do not list
what was left out, do not call it a loss, and do not propose a correction to put it back. Only
when the person asks whether a particular value was used do you answer that.

A correction replaces one piece for one recipient:

```bash
python3 scripts/campaign.py edit-narrative BATCH_ID NARRATIVE_ID --piece opening --text "…"
python3 scripts/campaign.py edit-narrative BATCH_ID NARRATIVE_ID --piece opening --restore
```

Propose the new text, change it after their yes, and read the narratives again to show the
result. **Never approve on your own.** The review gate exists so a person reads the text first,
and approving is what produces the videos and uses the credits. After their explicit approval:

```bash
python3 scripts/campaign.py approve BATCH_ID --yes
python3 scripts/campaign.py wait BATCH_ID
```

### 9. Report what was made

```bash
python3 scripts/campaign.py results BATCH_ID
python3 scripts/campaign.py narratives BATCH_ID
```

**The report goes in the conversation, in full.** Not in a file with a line that points to it,
and not as a summary: the person reads your answer, and it is the record of what was made in
their name.

Per recipient, by name:

- **the viewing page link**, in full. A `waiting` recipient has its link already, but the page
  shows no video until a colleague continues the batch in the app; the link stays the same. Say
  so, and report that link as not ready to send yet;
- **what the video says to them**: quote the personal pieces, and say which pieces are the same
  for everyone. Report the words as they are, and add a remark only for something wrong: a
  statement that is not in their data, or a fact that changed. A value of theirs that the
  video does not speak is no remark (step 8);
- **the message texts** that were made (`emailSubject` and `emailText`, `linkedinMessage`,
  `whatsappMessage`) and the preview images (`gifUrl`, `imageUrl`);
- only what the API returned. A campaign makes message texts for the channels chosen in the app;
  when there is no LinkedIn or WhatsApp text, say that none was made and do not write one;
- for a `failed` recipient: `failureReason`, and from `failureKind` who can do something about it
  (see [`references/when-it-stops.md`](references/when-it-stops.md)).

Close with what is true for the whole batch: **nothing was sent to anyone.** LatentCast makes the
video, the page and the message texts; sending the message is the person's own step, from their
own mail or CRM. Say how many succeeded and failed, and anything you left untouched on the
campaign.

**Sending is the next step, and it starts with the person, not with you.** Everything in the
report is made to be sent: the link, the preview image, the message texts. How it goes out is
theirs to choose: their own mail, a sequencer or scheduler, LinkedIn, WhatsApp, a CRM.

- **Unasked, do not send and do not go looking for a way to.** No search for a mail tool, a
  connector or a command on the machine, and no "connect your mailbox and I will deliver them".
  They asked for videos; say what is ready to send and stop there.
- **Asked, help.** When the person wants the messages sent, scheduled or loaded into a tool they
  have, do it with what they point you to. Before anything leaves: show each message in full with
  who it goes to and through which channel, check that the viewing page link opens, and get their
  yes for exactly that. A message to a real contact in their name cannot be taken back either.

A viewing page can be switched off and on again, for a recipient who should not see it yet:

```bash
python3 scripts/campaign.py viewing-page BATCH_ID MEMBER_ID off
```

## Where to stop and ask

| Before | Ask with |
|---|---|
| Adding recipients | The matching of columns to fields, what is empty, the warnings, the count |
| Inviting a presenter | Who is asked, that they get a consent request and possibly an e-mail |
| Starting a batch | Count, campaign, credits, review gate or not, how far it produces |
| Changing a narrative | The old text and the new |
| Approving narratives | Every piece quoted, your comparison with their data |
| Switching a viewing page off | Whose page, and that the link stops answering |
| Sending a message, when they asked for it | Each message in full, to whom, through which channel |

Stay inside what was asked. The request ends with the report, and sending is a new request (see
step 9): it is the person who opens it.

Reading never needs a question. One answer can cover two steps when the person saw the facts of
both: after you showed the matching and said what starting would use, "add them and start the
batch" is the yes for both. An instruction given before they saw anything never is.

## What the API cannot do

Say these plainly when they come up, and point to the app, instead of looking for a way around:

- change or remove a recipient that was added;
- delete a batch, or take a recipient out of a batch;
- restart a failed recipient, or pause, stop or unblock a batch;
- give a presenter's consent (it can ask for it), or finish their avatar or voice;
- change the campaign, its story or its settings;
- send the message to the recipient: LatentCast makes it, the person's own tools send it.

## Use the API's own words

Say `draft`, `running`, `awaiting_review`, `completed`, and for a recipient `queued`, `producing`,
`ready`, `failed`, as the API does: the person sees the same words in the app's API docs and in
any support conversation. The full list is in [`references/api.md`](references/api.md), together
with every call the script makes, for when you need to explain one.

The API documentation for people is at <https://www.latentcast.com/docs>.
