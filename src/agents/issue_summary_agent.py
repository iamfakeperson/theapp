import os
import sys

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, root_dir)

from src.prompts.prompts import ISSUE_SUMMARY_PROMPT
from src.agents.deepseek_base_agent import DeepSeek_AgentBase
from src.utils.logger import Logger

logger = Logger()


class IssueSummaryAgent(DeepSeek_AgentBase):
    def __init__(self):
        super().__init__(prompt_template=ISSUE_SUMMARY_PROMPT)

    def parse_response(self, response):
        return response["summary"]

    def execute(self, conversation_history):

        x = self.render_prompt(conversation_history=conversation_history)
        # Log the rendered prompt for debugging
        logger.log(x, color="neon_yellow", role="Issue Summary Agent Prompt")

        response_json = self.generate_response(x)
        response = self.parse_response(response_json)

        return {"summary": response}
