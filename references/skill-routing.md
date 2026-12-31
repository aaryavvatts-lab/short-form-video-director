# Routing
`scripts/route.py` is the router. It matches the style, takes the first available engine, and picks one primary, at most one supporting and two fallbacks per stage.

Roles: PRIMARY leads a stage. SUPPORTING improves it. SPECIALIZED is used only when the topic or look calls for it. FALLBACK replaces a failed primary. UNAVAILABLE needs a missing app or key. NOT APPLICABLE is everything else.

Override the router when the request clearly calls for another skill, and write why in creative-brief.md. Specialized matches are suggestions by name: read the skill's description before using one. Activate skills with the Skill tool by exact name; if a skill cannot be invoked, follow its SKILL.md directly. Never invent a name.
