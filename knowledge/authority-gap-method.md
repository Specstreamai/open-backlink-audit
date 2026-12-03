# The authority gap method

How to turn the referring domain gap in `seo-audit/gap.csv` into links that move rankings and AI answers.

## Why the gap works

A site that already links to your competitor has shown three things: it covers your category, it links out, and its editor accepts this kind of page. That makes it the shortest path to a new link. A site that links to two or more competitors is better still: its page is a list or a comparison, and lists get updated.

Google describes links as one of the signals it uses to find pages and to judge their relevance ([How Search works](https://developers.google.com/search/docs/fundamentals/how-search-works); [Link best practices](https://developers.google.com/search/docs/crawling-indexing/links-crawlable)). AI search engines retrieve from the same web: an answer engine that cites a "best X tools" page will name the products on that page. A gap domain is often both a ranking signal and a source an AI answer quotes.

## Step 1: Rank the gap

The script ranks gap domains by how many competitors they link to, then by SpecStream DA. Keep that order and cut:

* domains that link with `rel="sponsored"` or that sell placements (a paid link must be marked, per Google's [qualify outbound links](https://developers.google.com/search/docs/crawling-indexing/qualify-outbound-links) guide, and passes no ranking credit);
* sitewide footer or blogroll links;
* sites you would not want a buyer to see you on.

## Step 2: Read the linking page

For each of the top 10, open the page that links to the competitor. Name its type, because each type has its own path in:

| Page type | Path in |
|---|---|
| "Best X" list or comparison | ask the author to review your product; offer a trial account and one fact the list lacks |
| Review site or directory | create the listing yourself; most are free |
| Integration or partner page | build or document the integration, then ask to be listed |
| News story | give the reporter the next story: a dataset, a launch, a number nobody else has |
| Podcast or event page | pitch a guest spot with one specific topic |
| Forum or community thread | answer the question honestly where your product is the answer; most forum links are `ugc` and pass little credit, but they send buyers and AI engines read them |

## Step 3: Pitch one page at a time

A pitch works when it reads as written for that page alone. Name the page, the exact place your link fits and what its readers gain. Suggest your brand name as the anchor (see `anchor-spam-and-brand-salience.md`). Never offer money, a link exchange or a guest post with keyword links; Google's [spam policies](https://developers.google.com/search/docs/essentials/spam-policies#link-spam) list each of these as a link scheme.

## Step 4: Measure

Rerun the audit four to six weeks later with the same competitors. Count the gap domains that now link to you, and the change in referring domains and SpecStream DA. A link from a site that links to two competitors usually shows up in the next run's referring domains first; authority moves more slowly.

## Common mistakes

* Chasing high authority domains with no topical fit. A relevant site that links to your rivals beats a famous site that never will.
* Sending one template to fifty sites. Editors see it at once.
* Counting links instead of referring domains. Ten links from one site are one referring domain.
