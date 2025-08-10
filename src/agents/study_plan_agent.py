import os
import sys
from datetime import datetime, timezone
import pytz

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, root_dir)

from src.prompts.prompts import STUDY_PLANNER_AGENT_PROMPT
from src.agents.base_agent import AgentBase_Router
from src.utils.logger import Logger
from src.agents.deepseek_base_agent import DeepSeek_AgentBase

logger = Logger()


class StudyPlanAgent(DeepSeek_AgentBase):
    def __init__(self):
        super().__init__(prompt_template=STUDY_PLANNER_AGENT_PROMPT)

    def parse_response(self, response):
        return response["study_plan"]

    def execute(
        self, student_data, video_data, topic_weightage_data, time_preference, exam_name, live_classes, student_activity
    ):

        ist = pytz.timezone("Asia/Kolkata")
        current_time = datetime.now(ist)
        current_time_str = current_time.strftime("%Y-%m-%d %H:%M:%S")

        x = self.render_prompt(
            student_data=student_data,
            video_data=video_data,
            topic_weightage_data=topic_weightage_data,
            time_preference=time_preference,
            current_time=current_time_str,
            exam_name=exam_name,
            live_classes=live_classes,
            student_activity=student_activity,
        )
        # Log the rendered prompt for debugging
        logger.log(x, color="neon_yellow", role="Study Plan Agent Prompt")

        response_json = self.generate_response(x)
        response = self.parse_response(response_json)

        return {
            "response": "sure, here is your study plan",
            "study_plan": response,
            "res_save": response,
        }
