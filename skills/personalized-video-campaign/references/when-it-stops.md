# When it stops

What each stop means, who can do something about it, and what to tell the person. Give the API's
own sentence (`detail`, `failureReason`) first, then what it means for them.

## The start check says no

`start` answers `canStart: false` with one blocker per problem. The batch stays a draft and nothing
is used. Report every blocker, not only the first.

| `code` | Meaning | Who does what |
|---|---|---|
| `presenter_not_ready` | A presenter of these recipients cannot produce yet. One blocker per presenter, with their name, e-mail, the `reason` and how many recipients they present to | See the reasons below |
| `campaign_not_active` | The campaign's setup is not completed in the app, or it was deleted there | A colleague completes the campaign in the app |
| `no_credits` | The organization has no credits left | An admin adds credits in the app; then start again |
| `no_recipients` | The batch is empty | Nothing to start; make a batch with recipients |
| `batch_not_draft` | The batch was started already, or someone blocked it in the app. It is the only blocker listed | Read the batch's `status`: `blocked` is undone in the app; anything else means it runs or ran |

### A presenter cannot produce

The presenter is the person who speaks in the video. A recipient names theirs by e-mail, and that
person must be in the cast of the campaign's profile, with a finished avatar and voice and their
own consent.

| `reason` | Meaning | Who does what |
|---|---|---|
| `consent_missing` | The presenter has not given consent | **Only the presenter can.** They do it in their own LatentCast account, from the casting request they were sent. `presenters` says whether they were asked: with `inviteState` `not_invited`, `invite` asks them, after the person's yes; a colleague can also send the request from the cast of the profile in the app |
| `consent_outdated` | They consented to an earlier version of their avatar or voice | The presenter confirms again, the same way |
| `not_in_cast` | The e-mail is not in the profile's cast yet | `invite` adds and asks them, after the person's yes; or the recipients name another presenter |
| `no_cast` | The profile has no cast at all | `invite` sets it up and asks the presenters the recipients name, after the person's yes |
| `no_presenter` | These recipients name no presenter | The presenter's e-mail was left empty when they were added: a colleague fills it in the app |
| `avatar_or_voice_missing` | No finished avatar or voice | The presenter finishes their casting request |
| `voice_language_missing` | Their voice does not cover the story's language | A colleague arranges a voice for that language in the app |
| `rejected_in_review` | Their avatar or voice was sent back in review | The presenter redoes it from their casting request |
| `disabled` | A demo user that was switched off | Use a real presenter |

**A batch starts as one unit.** One presenter without consent holds back every recipient in the
batch, also those of other presenters, and the API cannot take a recipient out of a batch. So offer
the choices there are:

1. the presenter gives consent, and you start the batch afterwards;
2. a colleague takes that presenter's recipients out of the batch in the app, and you start the
   rest.

Say this before the batch is made when you can see it coming: if the recipients name more than one
presenter, make one batch per presenter, so one cannot hold back the other.

### What an invite answers

`invite --send` answers one `outcome` per address, and `mailQueued` says whether an e-mail goes
out. An organization can have these e-mails switched off; the request then waits in the
presenter's account all the same.

| `outcome` | Meaning | You |
|---|---|---|
| `request_opened` | The consent request waits in the presenter's account | Say so; they got an e-mail, and the answer is theirs: quick when they have an avatar and a voice, longer when they are new |
| `account_invited` | They had no account: one was made and they were invited by e-mail to set it up, then to consent | Say so; this takes two steps on their side |
| `already_asked` | They were asked before and have not answered | Do not ask again; the person can remind them |
| `already_consented` | They gave consent already | Read `presenters`: if they still cannot present, the `reason` says why |
| `declined` | They said no | Stop. The recipients need another presenter, chosen in the app |
| `not_reachable` | Nobody could be told: no account and no e-mail goes out, or the account is blocked | A colleague invites them in the app |
| `not_a_presenter` | No recipient of the campaign names this address, or the profile does not personalize the presenter | Check the address against the recipients |

## A call is refused

The script prints the API's problem and exits with 1. `code` says what, `detail` says it for a
person, `requestId` is what support asks for.

| `code` | Meaning | You |
|---|---|---|
| `UNAUTHENTICATED` | The key is unknown, revoked or expired, or the organization is paused | Stop. The person replaces the key in the app |
| `INSUFFICIENT_SCOPE` | The key only reads | Stop. Ask for a Read and write key. Do not retry |
| `ENTITLEMENT_DENIED` | The organization's plan does not include the API | Stop. Their admin decides |
| `NOT_FOUND` | No such id in this organization | Check where the id came from; a key sees only its own organization |
| `VALIDATION_FAILED` | A value was refused; `field` names it | Correct that value and say what you changed |
| `RECIPIENT_EXISTS` | A recipient id is on the canvas already. Nothing was added | Do not invent new ids. Run `waiting` and let the person decide |
| `BATCHES_CHANGED` | Someone else made a batch on this campaign in the meantime. Nothing was created | Run `create-batch` again |
| `BATCH_NOT_DRAFT` | The batch was started already, or is blocked | Read its state; never treat this as a failure of the start |
| `BATCH_NOT_IN_REVIEW` | The batch does not wait for approval (any more) | Read its state; it was probably released already |
| `PRESENTER_NOT_READY` | The start was refused because of a presenter | As above. The start check would have said so: run it first |
| `CAMPAIGN_TRIGGERED` | The campaign takes one recipient per request, not batches | Out of this skill's reach: pick a campaign whose `mode` is `batched` |
| `NO_CREDITS` | No credits left. The call did nothing | Stop and tell the person |
| `INVITE_LIMIT_REACHED` | The organization's keys asked as many new presenters today as a day allows (20), or this call would pass that. Nobody was asked | Stop. Tell the person: it is possible again the next day (UTC), or a colleague invites in the app now. Do not split the call to get under the limit unless they ask |
| `RATE_LIMITED`, `SERVICE_UNAVAILABLE` | Too many calls, or a short hiccup | The script waits and retries by itself; if it still fails, wait a minute |

The script builds every request itself, so these should not come up. If one does, give the
person the `detail` and the `requestId` and stop; do not try the call another way.

| `code` | Meaning |
|---|---|
| `INVALID_REQUEST` | An id is not a valid id, or the body could not be read |
| `METHOD_NOT_ALLOWED`, `NOT_ACCEPTABLE`, `UNSUPPORTED_MEDIA_TYPE` | The request was shaped wrongly |
| `KEY_NOT_ALLOWED` | The key was sent to an address outside the API: check `LATENTCAST_API_URL` |
| `FORBIDDEN` | The key is valid and may not do this |
| `CONFLICT` | The thing is in a state that does not allow the call; `detail` says which. Read it again |
| `INTERNAL_ERROR` | Something failed on LatentCast's side. Support can find it by the `requestId` |

**A write with no answer may still have arrived.** When the script says there was no answer to
`add-recipients`, `create-batch`, `start` or `approve`, read the state before sending it again:
`waiting` shows whether the recipients are there, `batches` whether the batch exists, `results`
whether it runs. Sending the same call again is safe, the API refuses the duplicate, but the
refusal is then good news, not an error.

**A warning is not a refusal.** `create-batch` and `waiting` can answer `warnings`, for example
`NO_REP_ROWS`: recipients that name no presenter. The batch is still made; the start check will
refuse it. Say so when you see it.

## A recipient failed

A batch that ends `completed_with_failures` has members with `status: failed`, each with a
`failureReason` and a `failureKind`.

| `failureKind` | Meaning | Who does what |
|---|---|---|
| `content` | The recipient's personal story did not pass the check | A colleague corrects it in the app |
| `profile` | The presenter or the campaign's setup stopped it | A colleague puts it right in the app |
| `system` | Nothing in their data is wrong | A colleague restarts the recipient in the app; support can help with the batch's id |

A failed recipient is restarted in the app; the API has no call for it. Report the ones that
succeeded as usual: their videos are made and stay.

## A batch does not move

| What you see | Meaning |
|---|---|
| `holdingForCredits: true` | The credits do not cover the next step. Nothing is lost; it goes on by itself once credits are added |
| `paused` | Someone paused it in the app. Recipients in production finish, the others wait |
| `stopped` | Someone stopped it in the app. What was not done is cancelled; videos already made stay |
| `running` for a long time with counts that still change | Normal. A video takes minutes |
| `running` for more than half an hour with counts that do not change | Tell the person, with the batch's id; a colleague looks in the app |
