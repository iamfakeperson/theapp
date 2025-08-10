import os
import sys

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, root_dir)

from src.prompts.prompts import PLANNER_AGENT_PROMPT
from src.agents.base_agent import AgentBase_Router
from src.utils.logger import Logger

logger = Logger()

from src.agents.deepseek_base_agent import DeepSeek_AgentBase


class DeepSeekPlannerAgent(DeepSeek_AgentBase):
    def __init__(self):
        super().__init__(prompt_template=PLANNER_AGENT_PROMPT)

    def parse_response(self, response):
        return response["response"]

    def execute(self, conversation_history, user_input, conversationId, exam_name):
        x = self.render_prompt(
            conversation_history=conversation_history,
            user_input=user_input,
            conversationId=conversationId,
            exam_name=exam_name,
        )
        # Log the rendered prompt for debugging
        logger.log(x, color="neon_yellow", role="Planner Agent Prompt")

        response_json = self.generate_response(x)
        response = self.parse_response(response_json)

        return {"response": response, "res_save": response}


class PlannerAgent(AgentBase_Router):
    def __init__(self):
        super().__init__(prompt_template=PLANNER_AGENT_PROMPT)

    def parse_response(self, response):
        return response["response"]

    def execute(self, conversation_history, user_input, conversationId, exam_name):
        x = self.render_prompt(
            conversation_history=conversation_history,
            user_input=user_input,
            conversationId=conversationId,
            exam_name=exam_name,
        )
        # Log the rendered prompt for debugging
        logger.log(x, color="neon_yellow", role="Planner Agent Prompt")

        response_json = self.generate_response(x)
        response = self.parse_response(response_json)

        return {"response": response, "res_save": response}
