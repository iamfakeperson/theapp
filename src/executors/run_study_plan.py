import sys
import os
import json  # Added import for json operations

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, root_dir)

from src.agents.study_plan_agent import StudyPlanAgent
from src.utils.logger import Logger
from src.database.sql_prod import (
    get_student_data,
    format_topic_insights,
    connect_db,
    disconnect_db,
)
from src.database.mongo import get_all_video_topics, get_all_sample_weightage_data

logger = Logger()


class StudyPlanController:
    def __init__(self):

        self.study_plan_agent = StudyPlanAgent()

    def generate_study_plan(
        self, user_id: int
    ):  # Removed student_details from parameters

        try:
            if (
                not user_id
            ):  # user_id is int, so check for non-zero, or ensure it's positive if that's a constraint
                logger.log(
                    "Error: user_id not provided or invalid.",
                    color="red",
                    role="StudyPlanController",
                )
                raise ValueError("user_id is required and must be a valid identifier.")

            if not connect_db():
                logger.log(
                    "Error: Failed to connect to the database.",
                    color="red",
                    role="StudyPlanController",
                )
                raise ConnectionError(
                    "Failed to connect to the database for study plan generation."
                )

            logger.log(
                f"Fetching topic insights for user_id: {user_id}",
                color="cyan",
                role="StudyPlanController",
            )

            topic_insight_rows = get_student_data(user_id)

            if not topic_insight_rows:
                logger.log(
                    f"No topic insights found for user_id: {user_id}. Cannot generate study plan.",
                    color="yellow",
                    role="StudyPlanController",
                )

                return {"study_plan": "No data available to generate a study plan."}

            raw_performance_insights = format_topic_insights(topic_insight_rows)
            # Convert the Python object to a JSON string
            json_performance_insights = json.dumps(raw_performance_insights)

            logger.log(
                f"Formatted student data (as JSON string) for user {user_id}: {json_performance_insights}",
                color="blue",
                role="StudyPlanController",
            )

            student_data_for_agent = {
                "performance_insights": json_performance_insights,  # Now a JSON string
                # **student_details # Removed as student_details is no longer passed
            }

            # Ensure name is present, similar to original logic
            # If student_details is removed, name will always be defaulted unless performance_insights contains it.
            # Assuming name is not critical or can be defaulted if not in performance_insights.
            if "name" not in student_data_for_agent:
                student_data_for_agent["name"] = f"Student {user_id}"

            # Log the entire student_data_for_agent structure as a pretty-printed JSON string for clarity
            logger.log(
                f"Calling StudyPlanAgent with student_data: {json.dumps(student_data_for_agent, indent=2)}",
                color="cyan",
                role="StudyPlanController",
            )

            video_topics = get_all_video_topics()  # Fetch video topics
            logger.log(
                f"Fetched video topics: {json.dumps(video_topics, indent=2)}",
                color="blue",
                role="StudyPlanController",
            )

            topic_weightage_data = (
                get_all_sample_weightage_data()
            )  # Fetch topic weightage data
            logger.log(
                f"Fetched topic weightage data: {json.dumps(topic_weightage_data, indent=2)}",
                color="blue",
                role="StudyPlanController",
            )

            # Default time preference when called directly (not through planner agent)
            default_time_preference = "No specific time preference mentioned. Please allocate study activities across suitable time slots."

            agent_response = self.study_plan_agent.execute(
                student_data=student_data_for_agent,  # performance_insights is now a JSON string within this dict
                video_data=video_topics,  # Pass fetched video topics
                topic_weightage_data=topic_weightage_data,  # Pass fetched topic weightage data
                time_preference=default_time_preference,
            )

            study_plan_content = agent_response.get("study_plan")

            if study_plan_content is None:
                logger.log(
                    f"StudyPlanAgent returned no 'study_plan' content.",
                    color="yellow",
                    role="StudyPlanController",
                )
                # Decide if this is an error or acceptable. For now, return it as is.

            logger.log(
                f"StudyPlanAgent generated plan: {study_plan_content}",
                color="light_green",
                role="StudyPlanController",
            )

            return {"study_plan": study_plan_content}

        except ValueError as ve:
            logger.log(
                f"ValueError in StudyPlanController: {str(ve)}",
                color="red",
                role="StudyPlanController",
            )
            raise
        except ConnectionError as ce:
            logger.log(
                f"Database ConnectionError in StudyPlanController: {str(ce)}",
                color="red",
                role="StudyPlanController",
            )
            # This could be re-raised as HTTPException(status_code=503, detail=str(ce)) in the API layer
            raise
        except Exception as e:
            logger.log(
                f"Unexpected error in StudyPlanController: {str(e)}",
                color="red",
                role="StudyPlanController",
            )
            raise
        finally:
            disconnect_db()
            logger.log(
                "Database connection closed after study plan generation.",
                color="magenta",
                role="StudyPlanController",
            )
