TASKS = {
    "story_plan": "Story planning",
    "script": "Script writing",
    "scene_generation": "Scene generation",
    "scene_svg": "SVG scene generation",
    "character_design": "Character design",
    "narration": "Narration writing",
    "captions": "Caption generation",
    "quality_check": "Quality checking",
    "consistency": "Story consistency",
    "translation": "Translation",
    "chat": "Project assistant",
    "memory_to_scenes": "Memory to scenes",
}

TASK_KEYS = list(TASKS.keys())

# Tasks whose route should prefer a JSON-capable model.
JSON_TASKS = {"story_plan", "scene_generation", "consistency", "memory_to_scenes", "character_design"}
