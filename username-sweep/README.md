# username-sweep

Broad username → accounts enumeration. Sherlock/Maigret-style coverage without an
external binary: it drives the community-maintained **WhatsMyName** dataset
(`data/wmn-data.json`, ~690 sites) over plain threaded HTTP. No API key, no browser.

This is the wide-net complement to `username-enum/` (which ships a small, curated,
hand-verified ~13-site list). Use `username-enum` for a fast, high-trust check;
use `username-sweep` when you need reach.

```bash
poetry run python username-sweep/username_sweep.py bella.tmz
poetry run python username-sweep/username_sweep.py bella.tmz --found-only
poetry run python username-sweep/username_sweep.py bella.tmz --cat dating,adult
poetry run python username-sweep/username_sweep.py bella.tmz --out investigations/bella.csv
poetry run python username-sweep/username_sweep.py --selftest     # offline, no network
```

- **Consumes:** a username/handle.
- **Emits:** profile URLs on sites where the handle resolves.
- **Cost:** free (direct HTTP).

## Detection is the dataset's own — and it soft-false-positives. ALWAYS run a control.
A hit means "the site returned its exists-signal for this handle." Many sites
soft-200 (serve a templated page for any string) or inject SEO spam, so the raw
verdict overcounts. **The decisive test is a garbage-handle control:** re-run the
same URLs with a string that cannot exist (e.g. `zxqwv9078bnmtmz`). A node is only
real if the garbage handle 404s / says "no such user" where your handle returns a
populated page.

Worked example (this is why the control is mandatory):

| Site | `bella.tmz` | garbage handle | account exists? | is it the subject? |
|------|-------------|----------------|-----------------|--------------------|
| Ko-Fi | 200 "Support Bella" | 404 empty | yes | NO — a different Bella |
| OpenStreetMap | 200 "bella" | 404 "No such user" | yes | NO — normalized to `bella` (JP mapper) |
| Calendly | 200, slug `bella` | 404 | yes | NO — normalized to `bella` = "Bella Eckert", UK |
| PatientsLikeMe | 200 "Bella" | 401 | yes | NO — member since 2007 (persona is 2023) |
| Peing | 200 "bella's Questionbox" | 200 "User does not exist" | yes | unconfirmed namesake |
| DIBIZ | 200 spam title | 404 | spam | NO — escort/SEO spam injection |
| Scribd | "exists" | — | no | no — search-query URL, always 200 |

"Account exists" and "is your subject" are different columns for a reason: every
row above is a *real* account and *none* of them is the subject. The exact handle
`bella.tmz` only truly existed on Snapchat + TikTok.

## A hit is a LEAD, not a link — and a distinctive handle can be a NAMESAKE
Confirmed-real accounts still are not proof of the same person. A rare handle
(`bella.tmz`) resolving across many sites usually means one operator — but that
operator may be a **namesake who legitimately owns the handle**, not your subject.
Before folding any node into a case file, tie it with a second independent signal
(same face, same bio, same linked account, same email). Pulling a node's page for
a real name / timezone / linked socials (as the suite's extract step does) is how
you decide whether the cluster is your subject, a decoy, or a stranger.

## The normalization trap — a control that 404s is NOT enough
The garbage-handle control proves a site isn't a blanket soft-200. It does **not**
prove the site matched your *exact* handle. Many platforms **normalize** a dotted
or decorated handle down to a shorter real account: querying `bella.tmz` silently
resolves to the common account `bella`, owned by an unrelated person. The page is
200 and real, the garbage control 404s, and you still have the wrong person.

Live example that burned this in: `calendly.com/api/booking/profiles/bella.tmz`
returned JSON with `"slug":"bella"` (not `bella.tmz`) and `"name":"Bella Eckert"`,
UK — a stranger. `patientslikeme.com/members/bella.tmz` returned a "Bella" who has
been a member since **2007**, impossible for a 2023 persona. Both looked like
confirmed cluster nodes; both were handle-normalization collisions to `bella`.

**Second control, always: confirm the returned account's own canonical id equals
what you queried.** Check the final redirected URL, the page's own profile
slug/@handle, or an API `slug`/`username` field. If the site echoes `bella` when
you asked for `bella.tmz`, it's a normalized namesake — discard it. Only an
*exact* handle echo counts toward a cluster.

## Extending / updating
Refresh the dataset:
`curl -sL -o data/wmn-data.json https://raw.githubusercontent.com/WebBreacher/WhatsMyName/main/wmn-data.json`
Dataset © Micah Hoffman / WhatsMyName contributors (community OSINT list).
