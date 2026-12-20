# Preview a Japanese X exercise

The **Weekly X practice preview** workflow on `main` supports manual runs only.
It uses a pinned version of the code on `codex/always-on-web` with read-only
repository access. It has no posting schedule, no Buffer credentials and no
step able to reserve or send a post.

## Preview

Open Actions, choose **Weekly X practice preview**, and run it on `main`. Check
the run summary for the public exercise, one tip and the link. This checks the
live Japanese index, sitemap, canonical URL, language and practice downloads.
The newest eligible guides take priority, followed by previously unshared
launch exercises. The reviewed vocabulary in `social_copy.py` supplies the copy.
No search query, page prose or personal data enters the message.

The initial empty ledger on `codex/social-state` contains only `attempts.json`.
Previewing a lesson never changes the ledger. Repeated previews may select the
same lesson. The development tests use simulated API responses.

## Inactive delivery code

The Python functions for Buffer and reservations are offline-tested only.
Do not activate them while the account is restricted. Live delivery would
require separate approval, a valid dedicated X account, a confirmed automated
label and a linked human-managed account. Check the Buffer Free plan and zero
prepaid credits. A [Buffer key](https://developers.buffer.com/guides/authentication.html)
can cover every channel accessible to its owner. Keep credentials out of files,
commands and logs.

A future workflow would need to check the specific channel and handle in a
main-only environment, reserve the JST date and slug with a separate limited
write job, and pass that exact reservation to a delivery job. The proposed
Thursday 12:17 Asia/Tokyo slot includes Japanese holidays. The delivery code
rejects manual runs and reruns. Buffer's sent status is required to confirm
delivery. A reservation alone does not establish delivery. A failed or uncertain
attempt must be reconciled before any retry.
