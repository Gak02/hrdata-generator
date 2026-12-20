# Weekly X practice post

The workflow `.github/workflows/social.yml` on `main` pins a reviewed commit from
`codex/always-on-web`. Updating this Python code requires reviewing and advancing
that pin. The sitemap and Japanese guide index are read from live GitHub Pages, so
publishing a supported guide requires no pin change.

## Setup

1. Use a dedicated public X profile, enable the automated account label, and
   confirm that the correct human-managed account is visibly linked. Connect the
   dedicated channel to Buffer Free.
2. Use the GitHub environment `hr-social` restricted to the `main` branch. Set
   environment variables `HR_X_HANDLE` (without @) and `HR_X_CHANNEL` (the
   24-character ID in Buffer's channel settings URL). Keep `HR_X_ENABLED` unset.
3. Check that Buffer has no prepaid credits. The [Buffer API](https://developers.buffer.com/guides/authentication.html)
   key can cover every channel accessible to its owner. Use only account read,
   posts read and posts write access where available. Save it directly as the
   environment secret `BUFFER_API_KEY`. Keep credentials out of files, commands
   and logs. Never replace an existing key used by another application.
4. Run **Weekly X practice** manually on main. A manual run only previews
   public copy and optionally checks the destination. Look for
   `Buffer read-only check passed.` before enabling delivery.
5. Once the destination, manager label and authorization are confirmed, set
   `HR_X_ENABLED` to `true` in the same environment. To pause, set it to
   `false` or disable this workflow. Allow an in-flight run to finish.

## Delivery

The Thursday schedule uses Asia/Tokyo at 12:17, including Japanese holidays.
Delayed jobs can run through the end of Thursday. A rerun cannot publish.
Only public Japanese lessons with verified canonical URLs and reachable practice
files qualify. The newest eligible guides take priority, followed by previously
unshared launch exercises. The copy comes from the approved vocabulary in
`social_copy.py`. Search data and page prose are never sent to Buffer.

A write-only task for reservations runs with GitHub contents write permission and
without the Buffer secret. It updates `attempts.json` on `codex/social-state`
before the single delivery attempt. The public record contains only the JST date
and guide slug. A reservation means that a send was authorized, not that it was
delivered. Only a Buffer status of `sent` confirms delivery. If a run fails
after reserving, inspect Buffer and X before considering any manual correction.
Previously reserved lessons are never selected again automatically.

No local daemon, paid model, scheduled replies, follow actions or DMs are used.
A disconnected Buffer channel requires reauthorization. GitHub can delay or
disable schedules in inactive public repositories. Check the Actions tab after
long periods without new lessons or reservations.
