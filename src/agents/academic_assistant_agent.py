import os
import sys

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, root_dir)

from src.prompts.prompts import ACADEMIC_ASSISTANT_PROMPT
from src.agents.deepseek_base_agent import DeepSeek_AgentBase
from src.utils.logger import Logger

logger = Logger()


class AcademicAssistantAgent(DeepSeek_AgentBase):
    def __init__(self):
        super().__init__(prompt_template=ACADEMIC_ASSISTANT_PROMPT)

    def parse_response(self, response):
        return response["response"]

    def execute(
        self, student_data, topic_weightage_data, user_question, conversation_history
    ):

        prompt = self.render_prompt(
            student_data=student_data,
            topic_weightage_data=topic_weightage_data,
            user_question=user_question,
            conversation_history=conversation_history,
        )

        logger.log(prompt, color="neon_yellow", role="Academic Assistant Agent Prompt")

        response_json = self.generate_response(prompt)
        response = self.parse_response(response_json)

        return {"response": response}
