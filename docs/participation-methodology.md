# Participation provenance methodology

Methodology `0.5` adds an aggregate view of who opens Issues and pull requests and how repository
contributions are distributed. It describes community structure; it is not an identity, intent, or
fraud classifier.

## Collection and privacy

Issues and pull requests retain only timestamps, state descriptors, public author login/type, and
GitHub's `author_association` value. Pull-request titles, bodies, branch names, patches, and commit
details are discarded. Contributor rows retain public login/type and contribution count; anonymous
rows retain no name or email. Usernames remain in local `raw.json` only.

All streams use bounded, deterministic page plans and report coverage. GitHub association values
reflect the relationship exposed for that event; they do not prove employment, current membership,
or who directed the activity.

## Aggregate categories

Event authors are grouped into repository owner, member/collaborator, prior contributor,
first-time participant, external, bot, or unknown. Reports show counts and shares, external-community
participation, pull-request merge/draft context, and aggregate overlap between external authors and
the selected Star microburst cohort.

Contributor output includes covered rows, anonymous rows, summed contributions, and owner/top-one/
top-three contribution shares when calculable. Organization-owned repositories have no single
owner contribution share.

## Interpretation boundary

Owner-created Issues can be normal planning and triage. External Issues can be support requests,
spam, or genuine community participation. Concentrated contributions are common in young or
maintainer-led projects. These measures are therefore `descriptive` and do not qualify an anomaly
evidence family. Public reports and ordinary answers remain aggregate and never list participant
usernames.
