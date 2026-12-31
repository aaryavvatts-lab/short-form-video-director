# Compatibility
- One engine owns the composition. Another engine only renders clips placed as footage.
- One owner per stage; supporting skills edit only that stage's files.
- A skill that offers to make the whole video is used only for the current stage.
- Never call this skill from inside itself.
- Helper workers never write the same file; give each its inputs and one output. Without helpers, work in order.
- Skills marked requires_approval (posting, browser cookies, settings, unverified programs) run only when the owner asks.
