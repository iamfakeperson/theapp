import os
import sys

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, root_dir)

from src.prompts.prompts import ADJUST_DIFFICULTY_AGENT_PROMPT
from src.agents.base_agent import AgentBase_Router
from src.agents.deepseek_base_agent import DeepSeek_AgentBase
from src.utils.logger import Logger

logger = Logger()


class RiskAdjustmentFactorAgent(DeepSeek_AgentBase):
    def __init__(self):
        super().__init__(prompt_template=ADJUST_DIFFICULTY_AGENT_PROMPT)

    def parse_response(self, response):
        return {
            "syllabus_coverage": response.get("syllabus_coverage"),
            "expected_student_proficiency": response.get(
                "expected_student_proficiency"
            ),
            "cognitive_load_requirement": response.get("cognitive_load_requirement"),
            "time_sensitivity_in_exam": response.get("time_sensitivity_in_exam"),
        }

    def execute(self, topic_name, exam_name):
        x = self.render_prompt(
            topic_name=topic_name,
            exam_name=exam_name,
        )
        logger.log(x, color="neon_yellow", role="Risk Adjustment Factor Agent Prompt")

        response_json = self.generate_response(x)
        response = self.parse_response(response_json)

        return {"response": response, "res_save": response}
