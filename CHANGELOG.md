# Changelog

## v2.0.0 (2026-12-24)

- Fixed: commas, semicolons and line breaks no longer produce a broken contact file
- Fixed: a card without a person's name now gives a valid contact, named after the company
- Fixed: the privacy text now says that the photo goes to OpenAI and when files are deleted
- Security: Gradio 6, Pillow 13 and current versions of everything else
- Security: the vault stays off unless a password protects the app
- Changed: the model is configurable with `OPENAI_MODEL` and defaults to `gpt-6-luna`, because `gpt-4o` is deprecated
- Changed: the login name comes from `GRADIO_USERNAME` and defaults to `admin`
- Added: photos are turned upright, scaled down and stripped of location data before sending
- Added: more tests and a GitHub Actions run

## v1.0 (2026-06-10)

- First version
