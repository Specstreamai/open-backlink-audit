# Open Backlink Audit

A free, open source backlink audit for Claude Code. Give it your domain and your competitors; it scores everyone's authority, finds the sites that link to your competitors and not to you, checks your anchor text for spam patterns, ranks the fixes, drafts the outreach and hands you a live authority badge.

It runs on the SpecStream Link Graph, an own web index that scores 223.9M domains. No API key, no account, no card.

## Install

In Claude Code:

```
/plugin marketplace add Specstreamai/open-backlink-audit
/plugin install open-backlink-audit@specstream
```

Then ask: *"Run a backlink audit for yourbrand.com against rival-one.com and rival-two.com."*

## Run the script on its own

The audit is one Python 3 file with no dependencies.

```bash
python3 skills/open-backlink-audit/scripts/backlink_audit.py \
  --domain yourbrand.com --competitors rival-one.com,rival-two.com \
  --brand "Your Brand" --keywords "best crm software"
```

See the format first, with fictional data and no network:

```bash
python3 skills/open-backlink-audit/scripts/backlink_audit.py --offline-sample
```

It writes `seo-audit/report.md`, `seo-audit/gap.csv` and `seo-audit/badge.md`.

## What the report holds

1. **Authority gap.** SpecStream DA (0 to 100), global rank and referring domains for you and each competitor, with each one's gap to you in points.
2. **Referring domain gap.** Domains that link to a competitor and not to you, ranked by how many competitors they link to, then by authority.
3. **Anchor profile.** Brand, URL, generic, exact match and other shares weighted by referring domains, with flags when one non brand anchor carries more than 10% of the profile.
4. **Site profile.** Pages indexed, outbound hosts, structured data and your most linked pages.
5. **Fix list.** The ranked work, from the data above.

Sample output (fictional data):

```
| Domain | SpecStream DA | Global rank | Referring domains | Gap vs you |
|---|---:|---:|---:|---:|
| rival-one.example | 58.7 | 20,411 | 2,140 | +17.5 |
| rival-two.example | 49.9 | 70,522 | 905 | +8.7 |
| **yourbrand.example** (you) | 41.2 | 182,340 | 310 |  |
```

## Free tools and limits

Without a key the script uses SpecStream's free tools, 10 runs a day per connection. A full audit for you and three competitors uses 6 of them. Raw answers are cached in `seo-audit/.cache/`, so a rerun the same day spends nothing, and a refused call still leaves a partial report that names what was skipped.

With `SPECSTREAM_API_KEY` set, the script calls the keyed Link Graph API: no daily cap, up to 100 referring domains per site. Prices are on [specstream.ai/backlinks-api](https://specstream.ai/backlinks-api).

## Knowledge base

* [`knowledge/authority-gap-method.md`](knowledge/authority-gap-method.md): how to turn a referring domain gap into links, step by step.
* [`knowledge/anchor-spam-and-brand-salience.md`](knowledge/anchor-spam-and-brand-salience.md): what Google's link spam policy says about anchors, and why brand anchors matter for AI answers too.
* [`knowledge/live-authority-badge-guide.md`](knowledge/live-authority-badge-guide.md): where the live badge belongs and how to embed it.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Related data and plans

* Link graph on the same key: [Backlinks API](https://specstream.ai/backlinks-api)
* Open samples with DOIs: [Open Web Authority 100K](https://zenodo.org/records/24798026) and [Open Web Authority 10K](https://zenodo.org/records/24770306)
* API reference, quickstarts and the MCP server: [specstream.ai/docs](https://specstream.ai/docs)
* Every request ready to run in Postman: [SpecStream API collection](https://www.postman.com/specstream-9463290/specstream/collection/b1o0cmn/specstream-api)
* Ready datasets searched in plain words: [dataset finder](https://specstream.ai/tools/dataset-finder)
* Current offers: [specstream.ai/deals](https://specstream.ai/deals)
* Monthly plans: Starter $49, Growth $199 and Scale $499, each fee paid back as API credit; Enterprise from $2,500 a month. Every new account starts with $2 of credit, no card: [specstream.ai/pricing](https://specstream.ai/pricing)

## License

MIT. Built by [SpecStream](https://specstream.ai), the live web data engine.
