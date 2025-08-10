import os
import sys

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, root_dir)

from src.prompts.prompts import (
    QUESTION_DIFFICULTY_AGENT_PROMPT,
    QUESTION_DIFFICULTY_AGENT_PROMPT_IPMAT,
)
from src.agents.deepseek_base_agent import DeepSeek_AgentBase_Router
from src.utils.logger import Logger

logger = Logger()


class DifficultyAgent(DeepSeek_AgentBase_Router):
    def __init__(self):
        super().__init__(
            prompt_template=QUESTION_DIFFICULTY_AGENT_PROMPT,
            prompt_template_ipmat=QUESTION_DIFFICULTY_AGENT_PROMPT_IPMAT,
        )

    def parse_response(self, response):
        concept_overlap = response.get("concept_overlap", [])
        number_of_steps = response.get("number_of_steps", [])
        reasoning_complexity = response.get("reasoning_complexity", [])
        trickiness_of_choices = response.get("trickiness_of_choices", "not applicable")
        estimated_time = response.get("estimated_time", [])
        text_length = response.get("text_length", [])

        return {
            "concept_overlap": concept_overlap,
            "number_of_steps": number_of_steps,
            "reasoning_complexity": reasoning_complexity,
            "trickiness_of_choices": trickiness_of_choices,
            "estimated_time": estimated_time,
            "text_length": text_length,
        }

    def execute(self, question_details):
        if "options" in question_details and question_details["options"]:
            # This is for questions with answers/options, so we use the main prompt
            x = self.render_prompt(question_answer_data=question_details)
        else:
            # This is for questions without answers (IPMAT)
            x = self.render_prompt(question_data=question_details)

        logger.log(x, color="neon_yellow", role="General Conversation Agent Prompt")

        response_json = self.generate_response(x)
        response = self.parse_response(response_json)

        return {"response": response, "res_save": response}
