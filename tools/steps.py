"""plan_steps: split a request with several parts into steps that are then done one at a time (core/assistant.py runs them)."""
from router import tool

@tool("plan_steps", "Split a request that has several parts into short steps, done one at a time in order. Use it FIRST when "
      "the user asks for several things at once (e.g. fix names, then find missing episodes, then move the pictures out). "
      "Each step: one thing a skill can do, naming the folder or file.",
      {"type": "object", "properties": {"steps": {"type": "array", "items": {"type": "string"},
                                                  "description": "the steps in order, e.g. [\"Find missing episodes in F:\\\\Videos\\\\Family\", …]"}},
       "required": ["steps"]})
def plan_steps(steps):
    return "Planned: " + "; ".join(map(str, steps or []))
