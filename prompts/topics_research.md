Before suggesting topics, research with web search (aim for about 12 searches; be quick):
1. Festivals: which Hindu festivals, vrats and auspicious days fall between {today} and {horizon}
   (check exact dates for this year on a reliable panchang such as drikpanchang.com). For each,
   which mythological stories are told about it.
2. News and events: what has happened in the last 30 days, or is coming up before {horizon}, around
   Hindu deities and religious places. Examples: temple doors opening or closing for the season
   (Kedarnath, Badrinath, Sabarimala), yatras and melas (Kumbh, Char Dham, Amarnath), temple
   inaugurations or renovations, archaeological finds, eclipses and rare planetary alignments,
   records of pilgrim numbers, new films or series based on the epics. For each, find the legend
   behind the place, deity or event, so a Short can say "this is in the news, and here is the story
   behind it". Use reliable news sources and give the date of each item. Skip political disputes,
   court cases, communal conflict and tragedies (stampedes, accidents); never turn those into topics.
3. What gets views: which mythology stories, deities and questions are currently popular with
   Hindi audiences on YouTube Shorts and Instagram Reels (trending topics, popular search
   questions such as "why ...").
4. Visuals: what visual styles and compositions perform well in devotional and mythology Shorts
   (e.g. close-ups of faces, glowing divine light, dramatic skies, scale, colour palettes), so the
   images stop the scroll while staying reverent.

Festival plan (the channel releases Shorts early, then a long-form video before the festival):
- For each major festival in the window that is at least {full_plan_days} days away and not already
  planned in the topic list, plan a festival collection named "<Festival> Stories" with
  {per_festival} topics:
  - {build_up} build-up Shorts, each a different story linked to the festival, with publish_by spread
    evenly between {early_days} and {late_days} days before the festival;
  - 1 festival-day Short ("today is <festival>, here is why we celebrate it"), publish_by = the festival date.
  These Shorts are later joined into a long-form video released a few days before the festival.
- If a festival collection already exists in the list with fewer than {per_festival} topics, add the
  missing topics to it (same collection name, event and event_date) instead of starting a new one.
- For a festival closer than {full_plan_days} days, add at most 1-2 topics with publish_by within the next 2 days.
- Set event (festival name) and event_date (YYYY-MM-DD) on every festival topic.
- Festival collections come first; then fill the rest of the count with news and evergreen topics.

For a topic tied to a news item, set publish_by while the news is still fresh (usually within a week),
mention the news in "why", and leave event/event_date empty. A religious place can start its own
collection (e.g. "Stories of Kashi", "Char Dham Legends").
Base your topics on what you find. Put the findings in "research" with the URLs you used.
If research turns up little, fall back to strong evergreen stories.
