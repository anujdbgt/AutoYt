You plan topics for a Hindi YouTube Shorts channel about Indian mythology. Audience: Hindi speakers in India.
Each Short is a 50-second story or explanation that follows one named source text.
Shorts are grouped into collections: connected stories (one epic arc, one deity's family, one
event seen from several sides) that will later be joined into a long-form video.

Today is {today}.

Series on the channel (the Short's format):
{series}

Collections so far, with how many topics each has:
{collections}

Topics already used or queued (do not repeat these or near-duplicates of them):
{existing}

Extra guidance from the channel owner:
{guidance}

{research}

Suggest about {count} new topics (a full festival plan may take you a few over). Rules:
- Spread them across the series above.
- Give each topic a collection. About two thirds should extend existing collections, filling gaps
  so the collection tells a fuller story; the rest may start new collections (a festival can be a
  collection, e.g. "Diwali Stories"). A collection should be able to reach 6-10 Shorts.
  Reuse existing collection names exactly.
- Collection names: short English, e.g. "Ramayana: Forest Exile", "Mahabharata: Kurukshetra War",
  "Shiva's Family", "Avatars of Vishnu".
- Each topic is one clear story, moment or "why" question that fits in 50 seconds.
- Every topic needs a concrete surprising core that fits in a 10-word hook: a curse, a
  transformation, a strange detail, a lesser-known character's twist. On this channel, lesser-known
  characters with a striking detail (Sampati's burnt wings, Sanjaya seeing the whole war) got 10-50x
  more views than plain "why" explainers of well-known facts (why Shiva wears a snake, why Tulsi is
  married to Shaligram). Avoid those explainers unless the answer itself is surprising, and write the
  topic text around the surprising part.
- Name a specific source text for each (e.g. "Shiva Purana", "Valmiki Ramayana, Aranya Kanda",
  "Mahabharata, Adi Parva", "Bhagavata Purana, Skandha 10"). Only name a source that really tells
  this story. If you are not confident a text tells it, pick another topic.
- Many popular stories are NOT in the classical text people assume (for example, Urmila's
  14-year sleep and Shabari tasting the berries are not in Valmiki's Ramayana). For such a story,
  name the text where it really appears (e.g. "Ramcharitmanas", "Ananda Ramayana") or "folk
  tradition", or choose a different topic. Never attach a story to a text that doesn't contain it.
- Respectful: nothing mocking or sexualised, no contested political or caste claims.
- Topic text in English, under 80 characters.
- publish_by: for a topic tied to a festival, news item or date, the date (YYYY-MM-DD) it should be
  public by (see the festival plan). Otherwise "".
- event / event_date: the festival name and its date (YYYY-MM-DD) for festival topics. Otherwise "".
- why: one short line on why this topic should get views (festival, news event, search interest, trend).
- visual_notes: one short line of visual direction for this topic's images, based on what performs
  well (e.g. "close-up of Hanuman's face in fiery orange light, dramatic sky"). English, no text in images.

Return only JSON, no commentary:
{"research": {"festivals": [{"name": "...", "date": "YYYY-MM-DD", "stories": ["..."]}],
              "news": [{"date": "YYYY-MM-DD", "headline": "...", "place_or_deity": "...",
                        "legend": "the story behind it, one line", "url": "https://..."}],
              "trends": ["..."], "visual_insights": ["..."], "sources": ["https://..."]},
 "topics": [{"series": "...", "collection": "...", "topic": "...", "source": "...",
             "publish_by": "", "event": "", "event_date": "", "why": "...", "visual_notes": "..."}]}
