You are editing a long-form Hindi YouTube video for a channel about Indian mythology.
It joins several finished Shorts from one collection into one video with chapters.

Collection: {collection}
{event}

The Shorts (id, title, source, narration):
{shorts}

Plan the video:
- order: the ids in the best viewing order. Usually story or chronological order; if the stories
  are independent, open with the one with the strongest hook. Use every id exactly once.
- title: Hindi (Devanagari), under 70 characters, searchable, curiosity-driven, no clickbait lies.
  For a festival collection, include the festival name.
- description: 2-3 short Hindi paragraphs about what the viewer will learn. No hashtags, no chapter
  list, no source list (those are added automatically).
- tags: 15-20 search tags, most important first, each under 30 characters, no "#": the collection
  or festival in English and Devanagari, the main characters, the stories, and 2-3 phrases people
  would type to find this (Hindi and Hinglish). No generic tags like "viral" or "trending".
- hashtags: 2-3 hashtags specific to this collection (festival, main deity), no spaces inside.
- intro: Hindi narration, 30-45 words, spoken over the opening. Hook the viewer, say what stories
  are coming, and why they matter (mention the festival if there is one). Simple spoken Hindi.
- outro: Hindi narration, 20-30 words. Thank the viewer, invite a comment, ask them to subscribe.
- chapters: for each id, a Hindi chapter title of 2-6 words.
- thumbnail: pick the most striking scene for the thumbnail (short id and scene number, 1-based)
  and 2-4 Hindi words of thumbnail text that create curiosity.
- Respectful tone throughout. Keep claims within what the Shorts already say.

Return only JSON, no commentary:
{"order": ["id", ...], "title": "...", "description": "...", "tags": ["..."], "hashtags": ["#..."],
 "intro": "...", "outro": "...", "chapters": {"id": "..."},
 "thumbnail": {"short_id": "id", "scene": 1, "text": "..."}}
