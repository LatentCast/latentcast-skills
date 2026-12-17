# Guide mode: when you cannot make the calls

Some assistants have no shell, or a shell without network. You then cannot run the script, and
you must not pretend you did. You still do most of the work: the person runs each command on their
own computer and pastes the answer back.

## What changes

- **Say it at the start**: "I cannot reach the API from here, so I prepare each step and you run
  it." Ask whether they have Python 3.10 or later and a terminal.
- **The key stays with them.** They set `LATENTCAST_API_KEY` in their own terminal. Never ask them
  to paste it, and tell them not to.
- **One command at a time.** Give the exact command, say what it does and whether it changes
  anything, and wait for the pasted answer before the next one.
- **You still prepare the recipients file**: read the pasted `story` answer first, then match
  their columns to the campaign's fields from the pasted `campaign` answer, and give them the JSON to save as `recipients.json`.
- **The stops are the same.** `add-recipients` and `invite` without `--send`, `start` and
  `approve` without `--yes` first; you read the pasted answer, explain it, and only then give the command with the
  switch. The person typing the switch is their yes.
- **You still do the reading**: quote the narratives from the pasted answer, check them against
  their data for what is wrong, not for what is missing, and write the final report from the pasted results.

## The order

```bash
python3 campaign.py check-key
python3 campaign.py campaigns --name "…"
python3 campaign.py campaign CAMPAIGN_ID
python3 campaign.py story CAMPAIGN_ID
python3 campaign.py add-recipients CAMPAIGN_ID recipients.json
python3 campaign.py add-recipients CAMPAIGN_ID recipients.json --send
python3 campaign.py presenters CAMPAIGN_ID
python3 campaign.py invite CAMPAIGN_ID EMAIL
python3 campaign.py invite CAMPAIGN_ID EMAIL --send
python3 campaign.py create-batch CAMPAIGN_ID --rows ROW_ID,ROW_ID
python3 campaign.py start BATCH_ID
python3 campaign.py start BATCH_ID --yes
python3 campaign.py wait BATCH_ID
python3 campaign.py narratives BATCH_ID
python3 campaign.py approve BATCH_ID --yes
python3 campaign.py results BATCH_ID
```

The script is one file with no dependencies: `scripts/campaign.py` in this skill. If the person
does not have it, they can download it from the skill's repository; do not retype it for them.

## Without Python either

Then the person works in the LatentCast app, and you help with what you can do from the
conversation: preparing and checking the recipients, reading narratives they paste, and wording
the messages. Do not write raw requests for them to send by hand.
