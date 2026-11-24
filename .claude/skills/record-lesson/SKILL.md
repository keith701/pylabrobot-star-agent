---
name: record-lesson
description: Turn feedback into something the agent remembers - a shared lesson for everyone (knowledge/lessons.md, committed to git) or a personal preference (users/<name>/preferences.md). Use when someone corrects the agent, reports how a protocol ran on the real STAR, states a preference, or says "remember this".
---

# Record a lesson or preference

## 1. Work out what was learned

From the conversation, state the lesson as a concrete, testable rule. Bad: "be careful with
DMSO". Good: "For DMSO transfers under 10 uL, use 50 uL filter tips and surface_empty mode."
If you can't make it concrete, ask the user one clarifying question.

Check `knowledge/lessons.md` for an existing lesson it duplicates, refines or contradicts. A
contradiction: show both and ask which is right; the old one gets `SUPERSEDED by Lnnn`.

## 2. Shared or personal?

Ask (AskUserQuestion), suggesting the likely answer:
- **Shared lesson**: true for everyone using this STAR (hardware behaviour, labware, liquid
  handling, safety, lab conventions). Goes in `knowledge/lessons.md`.
- **Personal preference**: how this person likes to work (explanation detail, naming, default
  plate types they use). Goes in `users/<USERNAME>/preferences.md` (`echo $USERNAME`).

## 3. Show the exact text and ask before saving

Show the full entry exactly as it will be written. Shared lessons use the format in
`knowledge/lessons.md` with the next free number, `From:` = the person's name (ask if you don't
know it), today's date, and the source (user feedback | simulation | hardware run). Personal
preferences are a dated bullet list.

The person may approve their own lessons. Save only after a clear yes. If they edit it, show the
final version again.

## 4. Apply it

- Shared lesson: append to `knowledge/lessons.md`. If it implies a change to a template,
  `star_agent/`, or `knowledge/*.md` (e.g. a dead volume, a hardware fact), propose that change
  separately and make it only if they agree; then run `python -m pytest -q`.
- Offer to commit (`Add lesson Lnnn: <title>`) and push so the rest of the team gets it.
- Personal: write to `users/<USERNAME>/preferences.md` (create the folder if needed). Never commit.

## 5. Use it now

If the lesson affects the protocol being worked on, apply it to that protocol and re-simulate.
