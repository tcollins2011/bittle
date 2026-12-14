"""
agent.py - Claude drives the Bittle: look -> decide -> act, repeat.

Usage (on the Pi, venv active, ANTHROPIC_API_KEY set):
    python agent.py "look around, then sit facing the brightest window"

Ctrl-C at any time stops the run and puts the dog in rest.
"""

import base64
import sys
import time

import anthropic

from bittle import Bittle, GAITS, SAFE_SKILLS, TURNS
from camera import Camera

MODEL = "claude-sonnet-5-5"
MAX_STEPS = 30
MAX_SECONDS = 300

SYSTEM = f"""You control a small quadruped robot dog (Petoi Bittle X) through tools.
A camera on the front of its body looks forward and slightly down.
Work in small steps: look, make one move, look again.
Moves are short (walk <= 3 s, turn <= 2 s). The dog stops after each move.
Allowed skills: {sorted(SAFE_SKILLS)}. Never ask for anything else.
If you are unsure where you are, look before moving.
Call finish when the goal is done or clearly impossible."""

TOOLS = [
    {"name": "look",
     "description": "Take a photo from the dog's front camera.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "walk",
     "description": "Walk for a short time, then stop.",
     "input_schema": {"type": "object", "properties": {
         "direction": {"type": "string", "enum": sorted(GAITS)},
         "seconds": {"type": "number", "minimum": 0.2, "maximum": 3}},
         "required": ["direction", "seconds"]}},
    {"name": "turn",
     "description": "Turn in place for a short time, then stop.",
     "input_schema": {"type": "object", "properties": {
         "direction": {"type": "string", "enum": sorted(TURNS)},
         "seconds": {"type": "number", "minimum": 0.2, "maximum": 2}},
         "required": ["direction", "seconds"]}},
    {"name": "play_skill",
     "description": "Perform a safe, stationary skill.",
     "input_schema": {"type": "object", "properties": {
         "name": {"type": "string", "enum": sorted(SAFE_SKILLS)}},
         "required": ["name"]}},
    {"name": "finish",
     "description": "End the run and summarise what happened.",
     "input_schema": {"type": "object", "properties": {
         "summary": {"type": "string"}}, "required": ["summary"]}},
]


def run_tool(name, args, dog, cam):
    """Returns tool_result content (a string or a list with an image)."""
    if name == "look":
        b64 = base64.standard_b64encode(cam.jpeg()).decode()
        return [{"type": "image",
                 "source": {"type": "base64", "media_type": "image/jpeg", "data": b64}}]
    if name == "walk":
        return dog.walk(args["direction"], args["seconds"])
    if name == "turn":
        return dog.turn(args["direction"], args["seconds"])
    if name == "play_skill":
        return dog.skill(args["name"])
    return f"unknown tool {name}"


def main(goal):
    client = anthropic.Anthropic()
    dog, cam = Bittle(), Camera()
    messages = [{"role": "user", "content": goal}]
    start = time.time()
    try:
        for step in range(1, MAX_STEPS + 1):
            if time.time() - start > MAX_SECONDS:
                print("Time limit reached.")
                break

            resp = client.messages.create(
                model=MODEL, max_tokens=1024, system=SYSTEM,
                tools=TOOLS, messages=messages)
            messages.append({"role": "assistant", "content": resp.content})

            for block in resp.content:
                if block.type == "text" and block.text.strip():
                    print(f"[{step}] Claude: {block.text.strip()}")

            if resp.stop_reason != "tool_use":
                break

            results, done = [], False
            for block in resp.content:
                if block.type != "tool_use":
                    continue
                print(f"[{step}] -> {block.name} {block.input}")
                if block.name == "finish":
                    print("Summary:", block.input.get("summary", ""))
                    done = True
                    out = "ok"
                else:
                    try:
                        out = run_tool(block.name, block.input, dog, cam)
                    except Exception as e:   # bad args etc. go back to Claude
                        out = f"error: {e}"
                results.append({"type": "tool_result",
                                "tool_use_id": block.id, "content": out})
            messages.append({"role": "user", "content": results})
            if done:
                break
    except KeyboardInterrupt:
        print("\nStopped by you.")
    finally:
        dog.close()     # always rest
        cam.close()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit('usage: python agent.py "your goal"')
    main(sys.argv[1])
