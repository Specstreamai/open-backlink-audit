# Anchor spam and brand salience

What the anchor profile in `seo-audit/report.md` means, and what to do about it.

## The five anchor classes

| Class | Example for acme.com | What it signals |
|---|---|---|
| Brand | "Acme", "Acme Cloud" | the site is known by name |
| URL | "acme.com", "https://acme.com/docs" | a plain citation |
| Generic | "click here", "this site", "read more" | a natural link with no keyword intent |
| Exact match | "best crm software" (a money keyword you named) | keyword targeting |
| Other | any other phrase | topical descriptions, product names, or commercial phrases |

The script weights each anchor by the number of referring domains that use it, so one site that repeats an anchor a thousand times counts once.

## What Google says

Google's [spam policies](https://developers.google.com/search/docs/essentials/spam-policies#link-spam) list as link schemes, among others: buying or selling links that pass ranking credit, excessive link exchanges, large scale article marketing or guest posting campaigns with keyword rich anchor text links, and "links with optimized anchor text in articles, guest posts, or press releases distributed on other sites". Google's [link best practices](https://developers.google.com/search/docs/crawling-indexing/links-crawlable#anchor-text-placement) ask for anchor text that is descriptive, reasonably concise and relevant to the page it points to.

Since the Penguin update became part of Google's core algorithm in 2016, Google says it devalues spam links rather than demoting the whole site ([Google Search Central blog, September 2016](https://developers.google.com/search/blog/2016/09/penguin-is-now-part-of-our-core)). Manual actions for unnatural links still exist and show in Search Console ([Manual actions report](https://support.google.com/webmasters/answer/9044175)).

## Reading the flags

The script raises a flag when one exact match or other anchor carries more than 10% of the weighted profile, and a warning when exact match anchors pass 20% or brand plus URL anchors fall under 30%. These thresholds are the audit's own rule of thumb, not numbers Google publishes. Read a flag as a pointer to check, not a verdict:

* A flagged anchor that is your product's own name is fine; add it with `--brand` and rerun.
* A flagged commercial phrase from many unrelated sites, especially directories, press release wires or guest posts, is the pattern Google's policy names. Stop building it, ask the sites you control to change the text and let the rest age out.
* A disavow file is for links you did not build and cannot remove when you have a manual action or strong reason to expect one ([Disavow links](https://support.google.com/webmasters/answer/2648487)). Most sites never need it.

## Brand salience in AI answers

AI answer engines name products by name. When the web refers to you by your brand, the engine connects the brand to the topic; when it refers to you with a generic keyword phrase, it learns the phrase, not you. Brand anchors and brand mentions next to your category words are what make an engine say "Acme" when a buyer asks for the best tool in your category.

Research on generative engine optimization found that citing sources, adding quotations and adding statistics to a page raised its visibility in generative engine answers ([Aggarwal et al., GEO: Generative Engine Optimization, KDD 2024](https://arxiv.org/abs/2311.09735)). Pages that cite you by name are those sources.

## What a healthy profile looks like

* Brand and URL anchors lead.
* No single non brand phrase dominates.
* Exact match anchors come from pages where that phrase is the honest description, such as a list titled with it.
* Anchors vary because many people wrote them.

New links you ask for should suggest your brand name. You get the ranking signal from the link and the page around it, and the brand salience from the anchor.
