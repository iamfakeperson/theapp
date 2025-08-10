import os
import sys

# Add root directory to sys.path
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, root_dir)

import json
from bson.decimal128 import Decimal128
from src.agents.risk_adjustment_agent import RiskAdjustmentFactorAgent
from src.utils.logger import Logger
from src.database.mongo import (
    get_all_avg_clat_question_difficulty,
    update_avg_clat_question_difficulty,
    get_all_avg_ipmat_question_difficulty,
    update_avg_ipmat_question_difficulty,
)

logger = Logger()


class RiskAdjustmentFactorController:
    def __init__(self):
        self.agent = RiskAdjustmentFactorAgent()
        self.exam_name = "CLAT (Common Law Admission Test)"

    def run_adjustment(self):
        topics = get_all_avg_clat_question_difficulty()
        processed_count = 0
        error_count = 0
        errors = []

        for topic in topics:
            topic_name = topic["topicName"]
            avg_difficulty_factor_raw = topic["avg_difficulty_factor"]
            if isinstance(avg_difficulty_factor_raw, Decimal128):
                avg_difficulty_factor = float(avg_difficulty_factor_raw.to_decimal())
            else:
                avg_difficulty_factor = float(avg_difficulty_factor_raw)
            doc_id = topic["_id"]

            logger.log(
                f"Running RiskAdjustmentFactorAgent for topic: '{topic_name}' and exam: '{self.exam_name}'",
                color="blue",
                role="run_risk_adjustment_factor",
            )

            try:
                agent_output = self.agent.execute(
                    topic_name=topic_name, exam_name=self.exam_name
                )
                response = agent_output.get("response", {})

                logger.log(
                    f"Agent response: {response}",
                    color="green",
                    role="run_risk_adjustment_factor",
                )

                adjusted_avg_difficulty_factor = avg_difficulty_factor

                # Adjust based on syllabus_coverage
                if response.get("syllabus_coverage") == "Core":
                    adjusted_avg_difficulty_factor *= 0.8
                elif response.get("syllabus_coverage") == "Peripheral":
                    adjusted_avg_difficulty_factor *= 1.2

                # Adjust based on expected_student_proficiency
                if response.get("expected_student_proficiency") == "High":
                    adjusted_avg_difficulty_factor *= 0.8
                elif response.get("expected_student_proficiency") == "Low":
                    adjusted_avg_difficulty_factor *= 1.2

                # Adjust based on cognitive_load_requirement
                if response.get("cognitive_load_requirement") == "High":
                    adjusted_avg_difficulty_factor *= 0.8
                elif response.get("cognitive_load_requirement") == "Low":
                    adjusted_avg_difficulty_factor *= 1.2

                # Adjust based on time_sensitivity_in_exam
                if response.get("time_sensitivity_in_exam") == "More":
                    adjusted_avg_difficulty_factor *= 0.8
                elif response.get("time_sensitivity_in_exam") == "Less":
                    adjusted_avg_difficulty_factor *= 1.2

                # Determine Adjusted_Difficulty_lavel
                if adjusted_avg_difficulty_factor >= 17.9:
                    adjusted_difficulty_level = "Hard"
                elif 12.0 <= adjusted_avg_difficulty_factor < 17.9:
                    adjusted_difficulty_level = "Medium"
                elif 0 < adjusted_avg_difficulty_factor < 12.0:
                    adjusted_difficulty_level = "Easy"
                else:
                    adjusted_difficulty_level = "Undefined"

                updated_data = {
                    "Adjusted_avg_difficulty_factor": adjusted_avg_difficulty_factor,
                    "Adjusted_Difficulty_lavel": adjusted_difficulty_level,
                    "RiskAdjustmentFactorAgent": response,
                }

                update_avg_clat_question_difficulty(doc_id, updated_data)
                processed_count += 1
                logger.log(
                    f"Successfully updated topic: {topic_name}",
                    color="green",
                    role="run_risk_adjustment_factor",
                )

            except Exception as e:
                error_count += 1
                error_message = (
                    f"An error occurred while processing topic {topic_name}: {e}"
                )
                errors.append(error_message)
                logger.log(
                    error_message, color="red", role="run_risk_adjustment_factor"
                )

        return {
            "status": "completed",
            "processed_topics": processed_count,
            "failed_topics": error_count,
            "errors": errors,
        }


def run_agent():
    """
    Initializes and runs the RiskAdjustmentFactorAgent for each topic from the database.
    """
    ipmat_controller = IPMATRiskAdjustmentFactorController()
    ipmat_controller.run_adjustment()


class IPMATRiskAdjustmentFactorController:
    def __init__(self):
        self.agent = RiskAdjustmentFactorAgent()
        self.exam_name = "IPMAT (Integrated Program in Management Admission Test)"

    def run_adjustment(self):
        topics = get_all_avg_ipmat_question_difficulty()
        processed_count = 0
        error_count = 0
        errors = []

        for topic in topics:
            topic_name = topic["topicName"]
            avg_difficulty_factor_raw = topic["avg_difficulty_factor"]
            if isinstance(avg_difficulty_factor_raw, Decimal128):
                avg_difficulty_factor = float(avg_difficulty_factor_raw.to_decimal())
            elif (
                isinstance(avg_difficulty_factor_raw, dict)
                and "$numberDouble" in avg_difficulty_factor_raw
            ):
                avg_difficulty_factor = float(
                    avg_difficulty_factor_raw["$numberDouble"]
                )
            else:
                avg_difficulty_factor = float(avg_difficulty_factor_raw)
            doc_id = topic["_id"]

            logger.log(
                f"Running RiskAdjustmentFactorAgent for topic: '{topic_name}' and exam: '{self.exam_name}'",
                color="blue",
                role="run_risk_adjustment_factor_ipmat",
            )

            try:
                agent_output = self.agent.execute(
                    topic_name=topic_name, exam_name=self.exam_name
                )
                response = agent_output.get("response", {})

                logger.log(
                    f"Agent response: {response}",
                    color="green",
                    role="run_risk_adjustment_factor_ipmat",
                )

                adjusted_avg_difficulty_factor = avg_difficulty_factor

                # Adjust based on syllabus_coverage
                if response.get("syllabus_coverage") == "Core":
                    adjusted_avg_difficulty_factor *= 0.8
                elif response.get("syllabus_coverage") == "Peripheral":
                    adjusted_avg_difficulty_factor *= 1.2

                # Adjust based on expected_student_proficiency
                if response.get("expected_student_proficiency") == "High":
                    adjusted_avg_difficulty_factor *= 0.8
                elif response.get("expected_student_proficiency") == "Low":
                    adjusted_avg_difficulty_factor *= 1.2

                # Adjust based on cognitive_load_requirement
                if response.get("cognitive_load_requirement") == "High":
                    adjusted_avg_difficulty_factor *= 0.8
                elif response.get("cognitive_load_requirement") == "Low":
                    adjusted_avg_difficulty_factor *= 1.2

                # Adjust based on time_sensitivity_in_exam
                if response.get("time_sensitivity_in_exam") == "More":
                    adjusted_avg_difficulty_factor *= 0.8
                elif response.get("time_sensitivity_in_exam") == "Less":
                    adjusted_avg_difficulty_factor *= 1.2

                # Determine Adjusted_Difficulty_lavel
                if adjusted_avg_difficulty_factor >= 17.9:
                    adjusted_difficulty_level = "Hard"
                elif 12.0 <= adjusted_avg_difficulty_factor < 17.9:
                    adjusted_difficulty_level = "Medium"
                elif 0 < adjusted_avg_difficulty_factor < 12.0:
                    adjusted_difficulty_level = "Easy"
                else:
                    adjusted_difficulty_level = "Undefined"

                updated_data = {
                    "Adjusted_avg_difficulty_factor": adjusted_avg_difficulty_factor,
                    "Adjusted_Difficulty_lavel": adjusted_difficulty_level,
                    "RiskAdjustmentFactorAgent": response,
                }

                update_avg_ipmat_question_difficulty(doc_id, updated_data)
                processed_count += 1
                logger.log(
                    f"Successfully updated topic: {topic_name}",
                    color="green",
                    role="run_risk_adjustment_factor_ipmat",
                )

            except Exception as e:
                error_count += 1
                error_message = (
                    f"An error occurred while processing topic {topic_name}: {e}"
                )
                errors.append(error_message)
                logger.log(
                    error_message, color="red", role="run_risk_adjustment_factor_ipmat"
                )

        return {
            "status": "completed",
            "processed_topics": processed_count,
            "failed_topics": error_count,
            "errors": errors,
        }


if __name__ == "__main__":
    pass
