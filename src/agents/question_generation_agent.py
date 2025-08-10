import os
import sys

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, root_dir)

from src.prompts.prompts import ACADEMIC_ASSISTANT_AGENT_PROMPT
from src.agents.deepseek_base_agent import DeepSeek_AgentBase
from src.utils.logger import Logger

logger = Logger()


class QuestionGenerationAgent(DeepSeek_AgentBase):
    def __init__(self):
        super().__init__(prompt_template=ACADEMIC_ASSISTANT_AGENT_PROMPT)

    def parse_response(self, response):
        return response["data"]

    def execute(self, exam_name, topic_name, no_of_questions, sample_questions=None):
        if sample_questions is None:
            sample_questions = []

        x = self.render_prompt(
            exam_name=exam_name,
            topic_name=topic_name,
            no_of_questions=no_of_questions,
            sample_questions=sample_questions,
        )
        # Log the rendered prompt for debugging
        logger.log(x, color="neon_yellow", role="Question Generation Agent Prompt")

        response_json = self.generate_response(x)
        response = self.parse_response(response_json)

        return {
            "response": "sure, here are the questions",
            "data": response,
            "res_save": response,
        }
