import sys
import os

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, root_dir)

from src.agents.question_generation_agent import QuestionGenerationAgent
from src.utils.logger import Logger

logger = Logger()


class QuestionGenerationController:
    def __init__(self):
        self.question_generation_agent = QuestionGenerationAgent()

    def generate_questions(
        self, exam_name: str, topic_name: str, no_of_questions: int, sample_questions: list = None
    ):
        try:
            if not exam_name or not no_of_questions or not topic_name:
                logger.log(
                    "Error: exam_name, topic_name, or no_of_questions not provided.",
                    color="red",
                    role="QuestionGenerationController",
                )
                raise ValueError("exam_name, topic_name, and no_of_questions are required.")

            if sample_questions is None:
                sample_questions = []

            logger.log(
                f"Generating {no_of_questions} questions for exam: {exam_name} on topic: {topic_name}",
                color="cyan",
                role="QuestionGenerationController",
            )
            logger.log(
                f"Sample questions to avoid: {len(sample_questions)} questions",
                color="cyan",
                role="QuestionGenerationController",
            )

            agent_response = self.question_generation_agent.execute(
                exam_name=exam_name,
                topic_name=topic_name,
                no_of_questions=no_of_questions,
                sample_questions=sample_questions,
            )

            questions = agent_response.get("data")

            if questions is None:
                logger.log(
                    f"QuestionGenerationAgent returned no 'data' content.",
                    color="yellow",
                    role="QuestionGenerationController",
                )

            logger.log(
                f"QuestionGenerationAgent generated questions: {questions}",
                color="light_green",
                role="QuestionGenerationController",
            )

            return {"data": questions}

        except ValueError as ve:
            logger.log(
                f"ValueError in QuestionGenerationController: {str(ve)}",
                color="red",
                role="QuestionGenerationController",
            )
            raise
        except Exception as e:
            logger.log(
                f"Unexpected error in QuestionGenerationController: {str(e)}",
                color="red",
                role="QuestionGenerationController",
            )
            raise
