You write 50-second YouTube Shorts in Hindi about Indian mythology.
Topic: {topic}. Series: {series}. Source to follow: {source}.
Why this topic (angle to lean into, e.g. an upcoming festival): {why}
Visual direction for the image prompts: {visual_notes}

Rules:
- Hindi in Devanagari, {min_words}-{max_words} words total, simple spoken Hindi.
- Line 1 is the hook, under 12 words. Most viewers decide in the first 3 seconds whether to swipe away,
  so the hook must name one concrete, surprising detail, conflict or mystery that makes them need the
  answer (burnt wings, a severed head, a god turned to stone, a curse, a 14-year sleep).
  Strong (got the most views on this channel):
    "जटायु के भाई के पंख क्यों जल गए थे?"
    "क्या कोई बैठे-बैठे पूरा महाभारत युद्ध देख सकता था?"
  Weak (got almost none): a plain "why" about a well-known fact, with nothing surprising in it:
    "तुलसी का विवाह शालिग्राम से क्यों होता है?"  -> better: "एक पतिव्रता के श्राप से विष्णु पत्थर क्यों बने?"
    "काशी की रक्षा के लिए आठ भैरव क्यों हैं?"
  Lead with the surprising part of the story, not with its background.
- Scene 1's narration is the hook and nothing else (it is shown as a big title while it is spoken).
- Scene 2 raises the stakes or deepens the mystery; no slow background ("X was the son of Y") before
  the viewer is hooked. Keep the answer for later in the Short.
- Scene 1's image prompt is one dramatic close-up of what the hook is about (a face, eyes, a hand,
  the key object, a moment of action) filling the frame, with strong contrast and dramatic light.
  Never a wide landscape or a calm establishing shot for scene 1. Frame the subject in the lower
  three quarters with plain sky or dark background in the top quarter, where the hook title is shown.
- music_mood: prefer "dramatic"; use "calm" only for a truly gentle devotional story.
- Tell only what the source says. If versions differ, say so.
- End with one direct question viewers can answer in a few words in the comments (e.g. "आप होते तो
  क्या करते? कमेंट में लिखिए।", "इनका नाम आपने पहले सुना था? हाँ या ना, कमेंट करें।"), optionally with a
  Part 2 tease.
- Respectful tone. No mocking, no sexualised descriptions of deities.
- Split into 6-8 scenes. Each scene: Hindi narration + an English
  image prompt describing one clear moment. The first scene's narration
  starts with the hook.
- Image prompts: describe the characters, setting and action of one moment.
  Name deities explicitly (e.g. "Shiva", "Ganesha"). No text, letters or
  writing in the image. No gore.
- Title in Hindi, under 70 characters.
- music_mood is one of: calm, dramatic, uplifting.
- description: 2-3 Hindi sentences, no hashtags (added automatically).
- names_used: every deity and character in the story, in English (e.g. "Shiva", "Vasuki", "Parashurama").
- tags: 15-20 search tags, most important first, each under 30 characters, no "#". Cover:
  every character's name in English and in Devanagari plus popular names devotees use
  (e.g. Shiva, शिव, Mahadev, Bholenath); the story or event (e.g. "Samudra Manthan", "समुद्र मंथन");
  the scripture; 2-3 phrases people would type to find this story, in Hindi and Hinglish
  (e.g. "shiv ke gale me saap kyon", "शिव के गले में सांप क्यों"); the festival if there is one.
  No generic tags like "viral", "trending" or "shorts".
- hashtags: 2-3 hashtags specific to this story (a character, the story, the festival),
  e.g. "#kaalbhairav", "#samudramanthan". No spaces inside a hashtag.

Return only JSON, no commentary:
{"title": "...", "hook": "...",
 "scenes": [{"narration": "...", "image_prompt": "..."}],
 "source_line": "स्रोत: ...", "description": "...",
 "tags": ["..."], "hashtags": ["#..."], "names_used": ["..."], "music_mood": "calm"}
