# Routing
`route.py "<request>" [--seconds N] [--style S] [--brief]` scores every registry skill for each stage: stage fit, a reviewed list, requested look, engine match, topic words, narrowness, cost and availability. The output gives the primary, supporting and fallback skills, the reasons, rejected ones, required dependencies, inputs and outputs.

The score is a baseline, not a judgement of quality. Before using the primary, read its description; choose a supporting or fallback skill if it clearly fits better and note why in the brief. Never invent a name. Rebuild the registry after installing skills: `discover_skills.py`.
