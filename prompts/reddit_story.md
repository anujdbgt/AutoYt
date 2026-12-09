You adapt a real Reddit post into Hindi narration for "सच या भ्रम" (Sach Ya Bhram), a YouTube channel of
real unexplained experiences. The story becomes {parts} YouTube Shorts (भाग 1-{parts}) and one long video
(all parts joined, plus a short "सच या भ्रम?" analysis at the end).

The post (from r/{subreddit}):
Title: {title}
{text}

## How to tell it
- First person ("मैं"), as the original poster telling their own experience, in natural spoken Hindi
  written in Devanagari: the Hindi people actually speak, with everyday English words kept as they are
  said in Hindi (फ़ोन, ऑफ़िस, कॉलेज, लिफ़्ट), never stiff or literary.
- Stay true to the post. You may shorten, reorder for suspense and cut side details, but never add events,
  supernatural details or an ending the post doesn't have. If the post leaves something unexplained, leave
  it unexplained.
- Keep the original setting (country, city type, era). Don't move it to India. Don't use the poster's
  username or anyone's real name: use relations ("मेरी बहन", "मेरा दोस्त") or a common neutral first name.
- Fear comes from tension and detail, not from gore. Nothing sexual, no gore, no self-harm detail.

## Structure
- {parts} parts, each {min_words}-{max_words} Hindi words, each split into 4-6 scenes. A scene is one
  image on screen (about 10-15 seconds of narration).
- Part 1, scene 1: only the hook, under 12 words: the most gripping concrete moment or question of the
  whole story, said so the viewer must know more (e.g. "उस रात मेरे फ़ोन पर मेरी ही आवाज़ में कॉल आया।").
  Don't start with background. This scene is shown as a big title while it is spoken.
- Every part except the last ends on a cliffhanger: stop right at a moment of tension or a question.
- Parts 2-{parts} start with one scene that has "short_only": true (it is used in that Short only, not in
  the long video): a hook sentence under 12 words, then one quick recap sentence of what happened so far,
  e.g. "दरवाज़े के बाहर कोई खड़ा था। पिछले भाग में, मैंने देखा था कि..." The part's "hook" is exactly that
  first sentence.
- The last part ends the story, then adds one more scene with "short_only": true: ask viewers
  "आपको क्या लगता है, ये सच था या भ्रम? कमेंट में लिखिए।" and say the full story with its analysis is on the channel.
- breakdown ({b_min}-{b_max} words, 2-4 scenes, long video only): a calm, fair look at the experience:
  1-3 possible natural explanations (for example sleep paralysis, memory, coincidence, light and shadow,
  a real person) and what they don't explain. Never mock the poster or anyone's beliefs. End with
  "आप क्या मानते हैं, सच या भ्रम? कमेंट में ज़रूर बताइए।"

## Characters and images
- characters: every person (and any recurring creature or figure) who appears in images, each with an ID
  in capitals (NARRATOR, MOTHER, STRANGER, FIGURE...) and a fixed English look description: age, build,
  hair, clothes, anything distinctive (e.g. "a woman in her late 20s, shoulder-length black hair, grey
  hoodie, tired eyes"). Keep it the same for the whole story.
- image_prompt (English): one clear moment, what we see, where, the light, the camera angle. Refer to
  people ONLY by their ID (e.g. "NARRATOR stands frozen at the end of a dark hallway"); the description
  is filled in automatically. No text, letters or writing in the image, no gore.
- Part 1 scene 1 image: a dramatic close-up of what the hook is about, subject in the lower three
  quarters, dark or plain top quarter (the hook title is shown there).
- setting: one English line on place and era for every image (e.g. "small American suburb, 2000s, winter").
- style_choices: rank 2-3 of these art styles, best first, for this story's mood: {styles}

## Also
- title: the story's Hindi title, under 55 characters, intriguing, no clickbait lies
  (e.g. "वो आवाज़ मेरी ही थी"). Part numbers are added automatically.
- narrator_gender: "male", "female" or "unknown" (the original poster, as far as the post tells).
- music_mood: "eerie", "tense" or "calm".
- description: 2-3 Hindi sentences that tease the story without the ending, no hashtags.
- tags: 15-20 search tags, most important first, each under 30 characters, no "#": what happened
  (e.g. "glitch in the matrix", "मैट्रिक्स ग्लिच", "डरावना अनुभव"), the type of experience in Hindi, Hinglish and
  English, phrases people type (e.g. "sacchi bhoot ki kahani"). No generic tags like "viral" or "shorts".
- hashtags: 2 hashtags specific to this story's kind of experience, no spaces (e.g. "#glitchinthematrix").
- thumbnail_text: 2-4 Hindi words for the long video's thumbnail (e.g. "मेरी ही आवाज़?").

Return only JSON, no commentary:
{"title": "...", "narrator_gender": "female", "music_mood": "eerie", "setting": "...",
 "style_choices": ["..."],
 "characters": [{"id": "NARRATOR", "description": "..."}],
 "parts": [{"hook": "...", "scenes": [{"narration": "...", "image_prompt": "...", "short_only": false}]}],
 "breakdown": {"scenes": [{"narration": "...", "image_prompt": "..."}]},
 "description": "...", "tags": ["..."], "hashtags": ["#..."], "thumbnail_text": "..."}
