import sys
import os
import json

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, root_dir)

from src.agents.difficulty_agent import DifficultyAgent
from src.utils.logger import Logger
from src.database.sql_prod import connect_db, disconnect_db, fetch_all
from src.database.mongo import upsert_question_assessment


logger = Logger()

# This query should be parameterized to accept a testId and year
SQL_QUERY = """
SELECT
    items_q.id AS question_id,
    items_q.title AS question_title,
    item_data_content.data AS question_json_data,
    tq.subQuestionId AS test_sub_question_id,
    GROUP_CONCAT(DISTINCT topic.name SEPARATOR ', ') AS topic_names,
    GROUP_CONCAT(DISTINCT it.topicId SEPARATOR ', ') AS topic_ids
FROM
    QuestionBank.TestQuestion tq
JOIN
    QuestionBank.Items items_q ON tq.questionId = items_q.id AND items_q.typeId = 0
JOIN
    QuestionBank.ItemData item_data_content ON items_q.id = item_data_content.itemId
    AND item_data_content.usageId = 0
INNER JOIN
    QuestionBank.ItemTopics it ON tq.questionId = it.itemId
                               AND tq.subQuestionId = it.subItemId
                               AND it.deleted = 0
INNER JOIN
    QuestionBank.Topic topic ON it.topicId = topic.id AND topic.deleted = 0
WHERE
    tq.testId = %s
    AND tq.deleted = 0
    AND EXISTS (
        SELECT 1
        FROM QuestionBank.ItemAttributes ia_variant
        WHERE ia_variant.itemId = tq.testId
          AND ia_variant.itemType = 1
          AND ia_variant.attributeId = 15
          AND ia_variant.value = '2'
          AND ia_variant.deleted = 0
    )
    AND EXISTS (
        SELECT 1
        FROM QuestionBank.ItemAttributes ia_year
        WHERE ia_year.itemId = tq.testId
          AND ia_year.itemType = 1
          AND ia_year.attributeId = 16
          AND ia_year.value = %s
          AND ia_year.deleted = 0
    )
GROUP BY
    items_q.id,
    items_q.title,
    item_data_content.data,
    tq.subQuestionId
ORDER BY
    items_q.id
LIMIT 500;
"""


class DifficultyController:
    def __init__(self):
        self.difficulty_agent = DifficultyAgent()

    def assess_question(self, question_data):
        llm_response_payload = self.difficulty_agent.execute(question_data)
        qualitative_assessment = llm_response_payload.get("response")
        if not qualitative_assessment or not isinstance(qualitative_assessment, dict):
            logger.log(
                f"Error: LLM response was not in the expected format or empty. Payload: {llm_response_payload}",
                color="red",
                role="DifficultyController",
            )
            return None

        factor_scores = self._translate_llm_qualitative_to_factor_scores(
            qualitative_assessment
        )
        derived_scores = self._calculate_derived_scores(
            factor_scores, qualitative_assessment
        )

        return {
            "qualitative_assessment": qualitative_assessment,
            "factor_scores": factor_scores,
            "estimated_time_factor_score": derived_scores[
                "estimated_time_factor_score"
            ],
            "base_difficulty_score": derived_scores["base_difficulty_score"],
        }

    def process_questions_from_db(self, test_id, year):
        if not connect_db():
            logger.log(
                "Failed to connect to the database.",
                color="red",
                role="DifficultyController",
            )
            return

        try:
            db_results = fetch_all(SQL_QUERY, (test_id, year))
            if not db_results:
                logger.log(
                    f"No questions found for testId {test_id} and year {year}",
                    color="yellow",
                    role="DifficultyController",
                )
                return

            for row in db_results:
                self.process_row(row, test_id, year)

        except Exception as e:
            logger.log(
                f"An error occurred: {e}", color="red", role="DifficultyController"
            )
        finally:
            disconnect_db()

    def process_row(self, row, test_id, year):
        try:
            question_json_data = json.loads(row["question_json_data"])
            question_id = row["question_id"]
            question_title = row["question_title"]
            topic_names = row.get("topic_names", "").split(", ")
            topic_ids = row.get("topic_ids", "").split(", ")

            if (
                "subQuestion" in question_json_data
                and question_json_data["subQuestion"]
            ):
                self.process_sub_questions(
                    question_json_data,
                    question_id,
                    question_title,
                    topic_names,
                    topic_ids,
                    test_id,
                    year,
                )
            else:
                self.process_single_question(
                    question_json_data,
                    question_id,
                    question_title,
                    topic_names,
                    topic_ids,
                    test_id,
                    year,
                )

        except json.JSONDecodeError as e:
            logger.log(
                f"JSON decode error for question_id {row['question_id']}: {e}",
                color="red",
                role="DifficultyController",
            )
        except Exception as e:
            logger.log(
                f"Error processing row for question_id {row['question_id']}: {e}",
                color="red",
                role="DifficultyController",
            )

    def process_sub_questions(
        self,
        question_json_data,
        question_id,
        question_title,
        topic_names,
        topic_ids,
        test_id,
        year,
    ):
        for i, sub_q in enumerate(question_json_data["subQuestion"]):
            question_details = {
                "question": sub_q.get("question", ""),
                "options": [ans.get("text") for ans in sub_q.get("answers", [])],
                "answer": "",
            }
            assessment = self.assess_question(question_details)
            if assessment:
                upsert_question_assessment(
                    question_id=question_id,
                    question_name=question_title,
                    sub_question_id=i,
                    difficulty_factor=assessment["base_difficulty_score"],
                    qualitative_assessment=assessment["qualitative_assessment"],
                    factor_scores=assessment["factor_scores"],
                    estimated_time_factor_score=assessment[
                        "estimated_time_factor_score"
                    ],
                    topicsName=topic_names,
                    topicsId=topic_ids,
                    testId=test_id,
                    year=year,
                )

    def process_single_question(
        self,
        question_json_data,
        question_id,
        question_title,
        topic_names,
        topic_ids,
        test_id,
        year,
    ):
        question_details = {
            "question": question_json_data.get("question", ""),
            "options": [
                ans.get("text") for ans in question_json_data.get("answers", [])
            ],
            "answer": "",
        }
        assessment = self.assess_question(question_details)
        if assessment:
            upsert_question_assessment(
                question_id=question_id,
                question_name=question_title,
                difficulty_factor=assessment["base_difficulty_score"],
                qualitative_assessment=assessment["qualitative_assessment"],
                factor_scores=assessment["factor_scores"],
                estimated_time_factor_score=assessment["estimated_time_factor_score"],
                topicsName=topic_names,
                topicsId=topic_ids,
                trickiness_of_choices=assessment["qualitative_assessment"].get(
                    "trickiness_of_choices", "not applicable"
                ),
                testId=test_id,
                year=year,
            )

    def _translate_llm_qualitative_to_factor_scores(self, llm_assessment_dict):
        factor_scores = {}

        def get_score(text_value, mapping_general, default_score=0):
            if not isinstance(text_value, str):
                logger.log(
                    f"Warning: Expected string for scoring, got {type(text_value)}. Value: {text_value}",
                    color="yellow",
                    role="DifficultyController",
                )
                return default_score
            text_value_lower = text_value.lower()
            if "low" in text_value_lower:
                return mapping_general["low"]
            elif "medium" in text_value_lower:
                return mapping_general["medium"]
            elif "high" in text_value_lower:
                return mapping_general["high"]
            logger.log(
                f"Warning: Could not map '{text_value}' to a score category.",
                color="yellow",
                role="DifficultyController",
            )
            return default_score

        general_score_map = {"low": 2, "medium": 3, "high": 4}

        raw_steps = llm_assessment_dict.get("number_of_steps", "")
        factor_scores["number_of_steps_score"] = get_score(raw_steps, general_score_map)

        raw_concept = llm_assessment_dict.get("concept_overlap", "")
        factor_scores["concept_overlap_score"] = get_score(
            raw_concept, general_score_map
        )

        raw_text_length = llm_assessment_dict.get("text_length", "")
        if isinstance(raw_text_length, str):
            raw_text_length_lower = raw_text_length.lower()
            if "short" in raw_text_length_lower:
                factor_scores["text_length_score"] = 2
            elif "medium" in raw_text_length_lower:
                factor_scores["text_length_score"] = 3
            elif "long" in raw_text_length_lower:
                factor_scores["text_length_score"] = 4
            else:
                logger.log(
                    f"Warning: Could not map text_length '{raw_text_length}' to a score category.",
                    color="yellow",
                    role="DifficultyController",
                )
                factor_scores["text_length_score"] = 0
        else:
            logger.log(
                f"Warning: Expected string for text_length, got {type(raw_text_length)}. Value: {raw_text_length}",
                color="yellow",
                role="DifficultyController",
            )
            factor_scores["text_length_score"] = 0

        raw_reasoning = llm_assessment_dict.get("reasoning_complexity", "")
        factor_scores["reasoning_complexity_score"] = get_score(
            raw_reasoning, general_score_map
        )

        raw_trickiness = llm_assessment_dict.get("trickiness_of_choices", "")
        if isinstance(raw_trickiness, str):
            raw_trickiness_lower = raw_trickiness.lower()
            if "not applicable" in raw_trickiness_lower:
                factor_scores["trickiness_of_choices_score"] = 0
            else:
                factor_scores["trickiness_of_choices_score"] = get_score(
                    raw_trickiness, general_score_map
                )
        else:
            logger.log(
                f"Warning: Expected string for trickiness_of_choices, got {type(raw_trickiness)}. Value: {raw_trickiness}",
                color="yellow",
                role="DifficultyController",
            )
            factor_scores["trickiness_of_choices_score"] = 0

        for key in factor_scores:
            if factor_scores[key] == 0:
                logger.log(
                    f"Warning: Could not determine score for {key.replace('_score', '')}, assigned 0.",
                    color="yellow",
                    role="DifficultyController",
                )

        return factor_scores

    def _calculate_derived_scores(self, factor_scores, llm_assessment_dict):
        sub_score_map = {"low": 1, "medium": 2, "high": 3, "short": 1, "long": 3}

        def get_sub_score(text_value, default_score=0):
            if not isinstance(text_value, str):
                return default_score
            text_value_lower = text_value.lower()
            if "short" in text_value_lower:
                return sub_score_map["short"]
            if "low" in text_value_lower:
                return sub_score_map["low"]
            elif "medium" in text_value_lower:
                return sub_score_map["medium"]
            elif "long" in text_value_lower:
                return sub_score_map["long"]
            elif "high" in text_value_lower:
                return sub_score_map["high"]
            elif "not applicable" in text_value_lower:
                return 0
            return default_score

        steps_sub_score = get_sub_score(llm_assessment_dict.get("number_of_steps", ""))
        text_length_sub_score = get_sub_score(
            llm_assessment_dict.get("text_length", "")
        )
        reasoning_sub_score = get_sub_score(
            llm_assessment_dict.get("reasoning_complexity", "")
        )
        trickiness_sub_score = get_sub_score(
            llm_assessment_dict.get("trickiness_of_choices", "")
        )

        sub_scores_sum = (
            steps_sub_score
            + text_length_sub_score
            + reasoning_sub_score
            + trickiness_sub_score
        )

        estimated_time_factor_score = 0
        if 4 <= sub_scores_sum <= 6:
            estimated_time_factor_score = 2
        elif 7 <= sub_scores_sum <= 9:
            estimated_time_factor_score = 3
        elif sub_scores_sum >= 10:
            estimated_time_factor_score = 4
        else:
            logger.log(
                f"Warning: sub_scores_sum ({sub_scores_sum}) for estimated_time_factor_score was outside expected ranges (4-6, 7-9, 10+). Defaulting to 0.",
                color="yellow",
                role="DifficultyController",
            )
            estimated_time_factor_score = 0

        base_difficulty_score = (
            factor_scores.get("number_of_steps_score", 0)
            + factor_scores.get("concept_overlap_score", 0)
            + factor_scores.get("text_length_score", 0)
            + factor_scores.get("reasoning_complexity_score", 0)
            + factor_scores.get("trickiness_of_choices_score", 0)
            + estimated_time_factor_score
        )

        return {
            "estimated_time_factor_score": estimated_time_factor_score,
            "base_difficulty_score": base_difficulty_score,
        }


if __name__ == "__main__":
    # Example usage:
    controller = DifficultyController()
    # controller.process_questions_from_db(test_id='2252194', year='2020') # For sub-question type
    # controller.process_questions_from_db(test_id='2856194', year='2023') # For simple question type
