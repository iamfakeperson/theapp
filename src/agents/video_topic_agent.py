import os
import sys

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, root_dir)

from src.prompts.prompts import VIDEO_TOPIC_AGENT_PROMPT
from src.agents.base_agent import AgentBase_Router
from src.agents.deepseek_base_agent import DeepSeek_AgentBase
from src.utils.logger import Logger

logger = Logger()


class VideoTopicAgent(DeepSeek_AgentBase):
    def __init__(self):
        super().__init__(prompt_template=VIDEO_TOPIC_AGENT_PROMPT)

    def parse_response(self, response):
        return response["relevant_topics"]

    def execute(self, video_title, chapter_name, subject_name, topics):
        x = self.render_prompt(
            video_title=video_title,
            chapter_name=chapter_name,
            subject_name=subject_name,
            topics=topics,
        )
        logger.log(x, color="neon_yellow", role="Video Topic Agent Prompt")

        response_json = self.generate_response(x)
        response = self.parse_response(response_json)

        return {"response": response, "res_save": response}
