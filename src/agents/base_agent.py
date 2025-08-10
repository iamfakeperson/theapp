import sys
import os

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, root_dir)
from src.agents.llm_base import LLM_Router
from jinja2 import Template
import json
import os


class AgentBase_Router(LLM_Router):
    def __init__(self, prompt_template):
        super().__init__()
        self.prompt_template = prompt_template

    def render_prompt(self, **kwargs):
        prompt = Template(self.prompt_template)
        x = prompt.render(**kwargs)
        return x

    def generate_response(self, prompt):
        output = None
        attempts = 0
        max_attempts = 3
        while not isinstance(output, dict) and attempts < max_attempts:
            attempts += 1
            print(f"Attempt {attempts}: Generating response")
            try:
                response = self.step(prompt)
                print(f"Raw response: {response}")
                output = json.loads(response)
                print(f"Parsed response: {output}")
            except Exception as e:
                print(f"Error parsing response: {str(e)}")

        if not isinstance(output, dict):
            print("Failed to generate a valid response after maximum attempts")
            return {"error": "Failed to generate a valid response"}

        return output
