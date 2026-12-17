# The API behind the script

For when you have to explain a step, read an answer the script passed through, or say what a
state means. Use the script for the calls themselves.

- Address: `https://api.latentcast.com`. The script takes another one from `LATENTCAST_API_URL`.
- Every call carries `Authorization: Bearer <key>`. A key belongs to one organization and sees
  only that organization's campaigns.
- Bodies and answers are JSON. Times are UTC. A field without a value is left out, not null.
- A refusal is a problem object: `status`, `code`, `title`, `detail`, sometimes `field` and
  `retryAfterSeconds`, always `requestId`.
- Read a running batch every 10 to 15 seconds, not faster.

## The calls

| Script command | Call | Changes something |
|---|---|---|
| `check-key` | `GET /v1/me` | No |
| `campaigns` | `GET /v1/campaigns?mode=batched` | No |
| `campaign` | `GET /v1/campaigns/{id}` | No |
| `story` | the campaign call, then `GET /v1/profiles/{profileId}/story` | No |
| `presenters` | the campaign call, then `GET /v1/profiles/{profileId}/presenters` | No |
| `invite` | `GET /v1/profiles/{profileId}/presenters` | No |
| `invite --send` | `POST /v1/profiles/{profileId}/presenters/invite` | **Yes. Opens a consent request and can send mail** |
| `batches` | `GET /v1/campaigns/{id}/batches` | No |
| `waiting` | `POST /v1/campaigns/{id}/batches/plan` | No, but it needs a Read and write key |
| `add-recipients --send` | `POST /v1/canvases/{canvasId}/rows` | **Yes. Cannot be undone through the API** |
| `create-batch` | the plan call, then `POST /v1/campaigns/{id}/batches/bulk` | Yes: a draft batch |
| `start-check`, `start` | `GET /v1/batches/{batchId}/start-check` | No |
| `start --yes` | `POST /v1/batches/{batchId}/run` | **Yes. Starts production, uses credits** |
| `wait`, `results` | `GET /v1/batches/{batchId}`, `GET /v1/batches/{batchId}/members` | No |
| `narratives` | `GET /v1/batches/{batchId}/narratives` | No |
| `edit-narrative` | `PATCH /v1/batches/{batchId}/narratives/{narrativeId}` | Yes: the text the video speaks |
| `approve --yes` | `POST /v1/batches/{batchId}/approve-narratives` | **Yes. Releases production, uses credits** |
| `viewing-page on/off` | `POST /v1/batches/{batchId}/members/{memberId}/viewing-page/activate` or `/deactivate` | Yes: whether the link answers |

## How the pieces relate

- A **campaign** produces with one story, one cast of presenters and one set of settings, all
  made in the app. Its **canvas** is the sheet its recipients are on.
- The story, the presenters and the settings belong to the campaign's **profile** (`profile.id`
  in the campaign). Campaigns that produce with the same profile share its presenters: a consent
  given for one counts for the other.
- A recipient that is added is a **row** on the canvas, in no batch. A row has an `id` (the API's)
  and a `recipientId` (the person's own).
- A **batch** takes rows. A row is in at most one batch. **The plan proposes batches for every row
  that is in no batch yet**, also rows someone else added earlier; `create-batch` leaves all rows
  out except the ones named.
- A recipient inside a batch is a **member**, with its own `id`. Results and viewing pages are per
  member.
- A member's **narrative** is the text written for that recipient, in up to three pieces:
  `opening`, `context`, `closing`. A piece with `personalized: false` is the story's own text,
  the same for everyone. `edited: true` marks a piece that was corrected.

A narrative's `state` says whether there is text to read: `ready` (written), `generating` (being
written, read again shortly) or `not_generated` (nothing was written for this recipient).

## The campaign

| Field | Values |
|---|---|
| `mode` | `batched`: recipients are added and run in batches. `triggered`: one recipient per request; not for this skill |
| `status` | `active` starts batches. Anything else is finished in the app first |
| `reviewGate` | `true`: a batch stops at `awaiting_review` once its narratives are written |
| `producesUntil` | `personalized_stories`: a story per recipient and nothing more. `proxy_videos`: the presenter's clips too. `viewing_pages`: the video is rendered and published and its viewing page goes live. Only with `viewing_pages` does a recipient end `ready` with a link |
| `fields` | What a recipient can carry: `key`, `label`, `group`, `description`, `requirement`, `usedIn` |
| `profile` | The profile the campaign produces with: `id`, `name`, `status` |

`description` says what the field is for and how the campaign uses its value; a field the
campaign does not read today says so. `usedIn` says where the campaign speaks a field's value: `opening` (the story's first scene),
`closing` (its last), `context` (the scene the campaign adds), or an empty list when the spoken
text does not read the field. It comes from the campaign's settings. A field's `label` and `group`
are headings from the sheet and can name scenes the campaign does not use: trust `usedIn`.

## The story

`story` answers what the campaign's videos say before personalization.

| Field | What it is |
|---|---|
| `title`, `language` | The story's title and the language it is spoken in |
| `scenes` | Every scene in order: `number`, `narrative` (the spoken text) and `part` |
| `part` | `opening` or `closing`: this scene is rewritten per recipient. Absent: spoken as shown to everyone |
| `addsContextScene` | `true`: the campaign adds one scene about the recipient's company to every video |

## The presenters

`presenters` answers who presents for the campaign's profile.

| Field | What it is |
|---|---|
| `presenterPersonalized` | `false`: the profile presents with its own presenter and recipients name none |
| `hasCast` | `false`: no presenter was set up yet; the first invite sets it up |
| `items` | One entry per presenter: `email`, `name`, `canPresent`, `reason`, `inviteState`, `invitedAt`, `namedByRecipient` |
| `canPresent` | `true`: a batch with this presenter's recipients can start |
| `reason` | Why not, in the start check's words (see `when-it-stops.md`). Absent when they can present |
| `inviteState` | `not_invited`: never asked. `invited`: asked, the answer is theirs. `declined`: they said no |
| `namedByRecipient` | `true`: a recipient of the campaign names this presenter |

Adding recipients answers `presentersNotReady`: per profile (`profileId`, `profileName`) the
`presenters` of those recipients who cannot present now, in the same shape. A member of a batch
carries its `presenter` (`email`, `name`).

## A batch's `status`

| Status | Meaning |
|---|---|
| `draft` | Created, not started |
| `blocked` | A person held the draft back in the app. Only a person does this; it is undone there |
| `running` | Videos are being made. With `holdingForCredits: true` it rests until credits are added |
| `awaiting_review` | The narratives wait for approval. No video is made until then |
| `paused` | Paused in the app. Recipients in production finish, the others wait |
| `stopped` | Stopped in the app. What was not done is cancelled; videos already made stay |
| `completed` | Every recipient is done |
| `completed_with_failures` | Done, and some recipients failed |

`counts` says how many members are in each member status.

## A member's `status`

| Status | Meaning |
|---|---|
| `queued` | In the batch, not started. Every member of a draft reads `queued` |
| `producing` | Being made |
| `awaiting_review` | Its narrative waits for approval |
| `waiting` | Between two steps. Also where a recipient rests when the campaign does not produce up to viewing pages |
| `ready` | Done: the video and its viewing page are there and the previews and message texts were made. This is the moment to send |
| `failed` | With `failureReason` and `failureKind` |
| `cancelled` | The batch was stopped before this recipient was done |

## What a `ready` member carries

| Field | What it is |
|---|---|
| `viewingPageUrl`, `viewingPageActive` | The recipient's personal page. Left out while the page is switched off or after it expired |
| `gifUrl`, `gifLargeUrl` | An animated preview of five frames, for an e-mail (small) or a known contact (large) |
| `imageUrl`, `imageSmallUrl` | A still image of the video |
| `emailSubject`, `emailText` | A subject line and a personal paragraph for the e-mail that carries the link |
| `linkedinMessage`, `whatsappMessage` | Short messages, made only when the campaign has that channel |

A preview or a message text that could not be made is left out; the member is still `ready`.
