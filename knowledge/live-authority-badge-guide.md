# The live authority badge

`seo-audit/badge.md` holds a badge that shows your SpecStream DA and global rank, rendered live from the SpecStream Link Graph. It is an SVG served from `https://api.specstream.ai/v1/badge/authority?domain=<your domain>`, free and with no key. For stripe.com it reads "SpecStream DA: 71 / 100 · #265" on the day this guide was written.

## Embed it

HTML:

```html
<a href="https://specstream.ai/backlinks-api"><img src="https://api.specstream.ai/v1/badge/authority?domain=yourbrand.com" alt="SpecStream DA"></a>
```

Markdown (GitHub READMEs, docs sites):

```markdown
[![SpecStream DA](https://api.specstream.ai/v1/badge/authority?domain=yourbrand.com)](https://specstream.ai/backlinks-api)
```

Swap `yourbrand.com` for your domain. The image updates as the index updates; there is nothing to host or refresh.

## Where it belongs

* **Press or media kit page.** Journalists and partners look for a quick read of a site's standing; the badge gives it in one line.
* **About or trust page,** next to customer logos and certifications.
* **README of an open source project,** beside the build and version badges.
* **Partner and agency pages,** to show the authority of the sites you run.

Keep it off pages where it adds nothing for the reader, such as checkout or sign up.

## Good practice

* Keep the `alt` text. It describes the image for screen readers and for crawlers that do not render SVG.
* The badge link is a plain brand link with a short, non keyword anchor. If your site marks every badge or widget link with `rel="nofollow"`, add it; the badge works the same.
* The SVG is about 1 KB and is cached for a day at the edge, so it does not slow the page.
* One badge per page is enough.

## Why it helps your own links

A badge on your press page gives partners a ready reason to link to you with your brand name as anchor, the anchor class `anchor-spam-and-brand-salience.md` asks for. It also shows your progress: run the audit again after a link campaign and the badge shows the new score everywhere it is embedded.
